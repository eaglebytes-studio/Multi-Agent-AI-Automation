"""Provider-driven research, script, media, and upload orchestration."""
import json
import inspect
import logging
import tempfile
from pathlib import Path
from typing import Callable, Protocol
from urllib.parse import urlparse

import agents
import media_pipeline
import storage_pipeline
from text_normalization import normalize_strings, normalize_text

log = logging.getLogger("production_pipeline")


class ProductionError(Exception):
    """Raised when an upstream production provider returns unusable data."""


class HookValidationError(ProductionError):
    def __init__(self, hook_score: int, retries_used: int):
        super().__init__("The generated hook did not meet the minimum quality score")
        self.hook_score = hook_score
        self.retries_used = retries_used


class ResearchProvider(Protocol):
    def research(self, niche: str, platform: str) -> dict: ...


class ScriptProvider(Protocol):
    def create_script(self, topic: str, platform: str, research: dict) -> dict: ...


class MediaProducer(Protocol):
    def render_and_upload(self, script: dict, uploader) -> dict: ...


class LiveResearchProvider:
    def research(self, niche: str, platform: str, language: str = "en-US") -> dict:
        niche = normalize_text(niche)
        result = agents.call_llm(
            "Research current short-form video trends for this niche and return one distinct, "
            "timely topic and angle suitable for an original 30-45 second vertical video. "
            f"Return the topic and angle in {language}.\n"
            f"Niche: {niche}\nTarget platform: {platform}\n"
            'Return JSON with "selected_topic" and "angle_summary". Do not invent statistics or '
            "copy titles, dialogue, or scene sequences.",
            as_json=True,
            web_search=agents.llm_provider() == "gemini",
            gemini_max_attempts=2,
        )
        try:
            data = json.loads(result["text"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProductionError("Trend research returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise ProductionError("Trend research must return a JSON object")
        topic = data.get("selected_topic")
        angle = data.get("angle_summary")
        if not isinstance(topic, str) or not topic.strip() or not isinstance(angle, str) or not angle.strip():
            raise ProductionError("Trend research must include selected_topic and angle_summary")
        topic = normalize_text(topic.strip())
        angle = normalize_text(angle.strip())
        return {
            "selected_topic": topic,
            "angle_summary": angle,
            "video_context": agents.video_discovery_context(topic, gemini_max_attempts=1),
        }


class MockResearchProvider:
    def research(self, niche: str, platform: str) -> dict:
        return {
            "selected_topic": f"{niche.strip()} in three useful steps",
            "angle_summary": (
                "A practical, original explainer that turns the niche into three clear actions "
                "without claiming live trend data."
            ),
            "video_context": {
                "source": "dry_run_mock",
                "videos": [],
                "grounded_summary": "Mock context only; no external research request was made.",
            },
        }


def _dry_run_title(topic: str) -> tuple[str, bool]:
    words = topic.strip().split()
    title_words = [
        word if word.isupper() and len(word) <= 4 else word.capitalize()
        for word in words
    ]
    selected = []
    for word in title_words:
        candidate = " ".join((*selected, word))
        if len(candidate) > 30:
            break
        selected.append(word)
    was_truncated = len(selected) < len(title_words)
    if was_truncated and selected and selected[-1].lower() in {
        "a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with",
    }:
        selected.pop()
    if not selected:
        return "Quick Topic Guide", was_truncated
    return f"{' '.join(selected)} Guide", was_truncated


def _align_scene_voiceovers(script: dict) -> None:
    warnings = set(script.get("normalization_warnings", []))
    if not warnings.intersection({"voiceover_defaulted", "voiceover_truncated"}):
        return
    scenes = script.get("scenes", [])
    words = script.get("voiceover", "").split()
    if not scenes or not words:
        return
    for index, scene in enumerate(scenes):
        start = index * len(words) // len(scenes)
        end = (index + 1) * len(words) // len(scenes)
        scene["voiceover"] = " ".join(words[start:end])


class LiveScriptProvider:
    def create_script(self, topic: str, platform: str, research: dict) -> dict:
        video_context = dict(research.get("video_context") or {})
        existing_summary = video_context.get("grounded_summary", "")
        video_context["grounded_summary"] = (
            f"{existing_summary}\nResearch angle: {research['angle_summary']}"
        )
        return agents.content_script(
            topic,
            platform,
            hook_max_words=12,
            video_context=video_context,
            gemini_max_attempts=2,
            language=research.get("language", "en-US"),
        )["script"]


class MockScriptProvider:
    def create_script(self, topic: str, platform: str, research: dict) -> dict:
        title, title_was_truncated = _dry_run_title(topic)
        script = {
            "title": title,
            "hook": "Try this simple three-step approach.",
            "voiceover": (
                f"Start with {topic}. First, choose one small result you want to achieve and remove "
                "anything that distracts from it. Next, break the process into three visible steps. "
                "Show each step in a clean close-up, and add a short caption that explains the action. "
                "Then test the result once before repeating the process. A common mistake is trying "
                "to change everything at the same time. Keep the useful parts, adjust one detail, and "
                "compare what happened. This makes progress easier to understand and repeat. Save this "
                "guide, try the first step today, and share which change worked best. Start with one "
                "small result, then build from there."
            ),
            "scenes": [
                {
                    "visual": f"Vertical 9:16 close-up establishing shot about {topic}",
                    "on_screen_caption": "Start with one clear goal",
                },
                {
                    "visual": f"Vertical 9:16 practical demonstration of the key steps for {topic}",
                    "on_screen_caption": "Break it into three steps",
                },
                {
                    "visual": f"Vertical 9:16 result comparison and recap about {topic}",
                    "on_screen_caption": "Test, adjust, and repeat",
                },
            ],
            "description": f"A practical short-form guide to {topic}.",
            "caption": f"Try these simple steps for {topic}.",
            "hashtags": ["#Shorts", "#CreatorTips", "#QuickLearn", "#VideoTips"],
            "pinned_comment": "Which step will you try first?",
        }
        normalized = agents.parse_script(json.dumps(script))
        if title_was_truncated:
            normalized["normalization_warnings"].append("title_truncated")
        _align_scene_voiceovers(normalized)
        return normalized


class DryRunMediaProducer:
    def render_and_upload(self, script: dict, uploader) -> dict:
        with tempfile.TemporaryDirectory(prefix="production-dry-run-") as workdir:
            video_path = Path(workdir) / "dry-run.mp4"
            video_path.write_bytes(b"dry-run placeholder; no video was rendered")
            return {
                "status": "simulated",
                "media_url": uploader.upload(video_path, script["title"], dry_run=True),
                "duration_seconds": 30,
            }


class ConfiguredMediaProducer:
    def render_and_upload(self, script: dict, uploader, *, on_step: Callable[[str], None] | None = None) -> dict:
        renderer = media_pipeline.ConfiguredMediaRenderer()
        return renderer.render_with_uploader(script, uploader, on_step=on_step)


def _call_provider_with_language(method, *args, language: str):
    parameters = inspect.signature(method).parameters.values()
    supports_language = any(
        parameter.name == "language" or parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in parameters
    )
    if supports_language:
        return method(*args, language=language)
    return method(*args)


def _validate_public_mp4_url(value: object) -> str:
    if not isinstance(value, str):
        raise ProductionError("Storage provider did not return a media URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or not parsed.path.lower().endswith(".mp4"):
        raise ProductionError("Production requires a direct public HTTPS .mp4 URL")
    return value


def run_production(
    niche: str,
    platform: str,
    *,
    dry_run: bool,
    language: str = "en-US",
    on_stage: Callable[[str], None] | None = None,
    hook_scorer: Callable[[str], int] | None = None,
    on_step: Callable[[str], None] | None = None,
    research_provider: ResearchProvider | None = None,
    script_provider: ScriptProvider | None = None,
    media_producer: MediaProducer | None = None,
    uploader=None,
) -> dict:
    def stage(name: str) -> None:
        log.info("production_stage stage=%s event=start", name)
        if on_stage is not None:
            on_stage(name)

    if research_provider is None:
        research_provider = MockResearchProvider() if dry_run else LiveResearchProvider()
    if script_provider is None:
        script_provider = MockScriptProvider() if dry_run else LiveScriptProvider()
    if media_producer is None:
        media_producer = DryRunMediaProducer() if dry_run else ConfiguredMediaProducer()
    if uploader is None:
        uploader = storage_pipeline.get_uploader(dry_run=dry_run)

    niche = normalize_text(niche)
    language = normalize_text(language)
    stage("researching")
    research = _call_provider_with_language(
        research_provider.research,
        niche,
        platform,
        language=language,
    )
    research = normalize_strings(research)
    research["language"] = language
    log.info("production_stage stage=researching event=done")
    if on_step is not None:
        on_step("researching_done")
    selected_topic = research["selected_topic"]
    stage("scripting")
    retries_used = 0
    hook_score = 100
    for attempt in range(3):
        if on_step is not None:
            on_step("scripting_progress")
        script = _call_provider_with_language(
            script_provider.create_script,
            selected_topic,
            platform,
            research,
            language=language,
        )
        script = normalize_strings(script)
        script["language"] = language
        hook = script.get("hook")
        hook_score = hook_scorer(hook if isinstance(hook, str) else "") if hook_scorer else 100
        retries_used = attempt
        if hook_score >= 70:
            break
    else:
        raise HookValidationError(hook_score, retries_used)
    log.info("production_stage stage=scripting event=done")
    if on_step is not None:
        on_step("scripting_done")
    media_stage = "rendering" if not dry_run else "simulating_media"
    stage(media_stage)
    if isinstance(media_producer, ConfiguredMediaProducer):
        media = media_producer.render_and_upload(script, uploader, on_step=on_step)
    else:
        media = media_producer.render_and_upload(script, uploader)
    log.info("production_stage stage=%s event=done", media_stage)
    media_url = _validate_public_mp4_url(media.get("media_url"))
    return {
        "selected_topic": selected_topic,
        "angle_summary": research["angle_summary"],
        "script": script,
        "hook_score": hook_score,
        "retries_used": retries_used,
        "media": media,
        "media_url": media_url,
    }
