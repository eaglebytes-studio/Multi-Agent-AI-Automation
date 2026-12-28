"""Provider-driven research, script, media, and upload orchestration."""
import json
import inspect
import logging
import tempfile
import time
from pathlib import Path
from typing import Callable, Protocol
from urllib.parse import urlparse

import agents
import media_pipeline
import storage_pipeline
from text_normalization import normalize_strings, normalize_text

log = logging.getLogger("production_pipeline")
HOOK_MINIMUM_SCORE = 70
HOOK_WARNING_FLOOR = 50
AGENT_ROLES = (
    "trend_scout",
    "competitor_analyzer",
    "topic_ranker",
    "hook_writer",
    "script_architect",
    "retention_optimizer",
    "voiceover_producer",
    "caption_sync",
    "scene_director",
    "brand_compositor",
    "publish_dispatcher",
    "analytics_tracker",
)


def initial_agent_trace() -> list[dict]:
    return [
        {"agent_id": role, "role": role, "status": "pending", "latency_ms": 0}
        for role in AGENT_ROLES
    ]


class ProductionError(Exception):
    """Raised when an upstream production provider returns unusable data."""


class HookValidationError(ProductionError):
    def __init__(
        self,
        hook_score: int,
        retries_used: int,
        agent_trace: list[dict] | None = None,
    ):
        super().__init__(
            f"The generated hook scored {hook_score}/100, below the minimum quality "
            f"threshold of {HOOK_MINIMUM_SCORE}/100 (hard rejection below "
            f"{HOOK_WARNING_FLOOR}/100)"
        )
        self.hook_score = hook_score
        self.retries_used = retries_used
        self.minimum_score = HOOK_MINIMUM_SCORE
        self.warning_floor = HOOK_WARNING_FLOOR
        self.agent_trace = agent_trace or initial_agent_trace()


class ResearchProvider(Protocol):
    def research(self, niche: str, platform: str) -> dict: ...


class ScriptProvider(Protocol):
    def create_script(self, topic: str, platform: str, research: dict) -> dict: ...


class MediaProducer(Protocol):
    def render_and_upload(self, script: dict, uploader) -> dict: ...


class LiveResearchProvider:
    def research(
        self,
        niche: str,
        platform: str,
        language: str = "en-US",
        genre: str = "auto",
        visual_style: str = "real_cinematic",
        format_length: str = "short",
    ) -> dict:
        niche = normalize_text(niche)
        duration_guidance = {
            "short": "30-60 seconds, vertical 9:16, fast opening and frequent visual changes",
            "episode": "3-8 minutes, landscape 16:9, structured chapters and explanatory pacing",
            "film": "10-25+ minutes, landscape 16:9, sustained narrative arc and deliberate pacing",
        }[format_length]
        result = agents.call_llm(
            "Run three coordinated research roles in one fast JSON response. trend_scout finds "
            "3-5 current, distinct angles appropriate to the requested genre and duration; competitor_analyzer summarizes winning "
            "high-level hook patterns and cliches to avoid without copying any creator; topic_ranker "
            "chooses one original angle appropriate to the requested format. "
            f"Return audience-facing text in {language}.\n"
            f"Niche: {niche}\nTarget platform: {platform}\n"
            f"Genre: {genre}\nVisual style: {visual_style}\nFormat length: {format_length} ({duration_guidance})\n"
            'Return JSON shaped as {"trend_scout":{"trending_angles":[{"topic":"...","angle":"..."}]},'
            '"competitor_analyzer":{"winning_hook_patterns":["..."],"avoid_cliches":["..."]},'
            '"topic_ranker":{"selected_topic":"...","angle_summary":"..."}}. '
            "Do not invent statistics or copy titles, dialogue, or scene sequences.",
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
        trend_scout = data.get("trend_scout")
        competitor_analyzer = data.get("competitor_analyzer")
        topic_ranker = data.get("topic_ranker")
        if not isinstance(trend_scout, dict) or not isinstance(competitor_analyzer, dict) or not isinstance(topic_ranker, dict):
            raise ProductionError("Trend research omitted a logical agent result")
        trending_angles = trend_scout.get("trending_angles")
        if not isinstance(trending_angles, list) or not 3 <= len(trending_angles) <= 5:
            raise ProductionError("Trend scout must return 3-5 trending angles")
        normalized_angles = []
        for item in trending_angles:
            if not isinstance(item, dict):
                raise ProductionError("Trend scout returned an invalid angle")
            topic_text = item.get("topic")
            angle_text = item.get("angle")
            if not isinstance(topic_text, str) or not topic_text.strip() or not isinstance(angle_text, str) or not angle_text.strip():
                raise ProductionError("Trend scout angles require a topic and angle")
            normalized_angles.append({
                "topic": normalize_text(topic_text.strip()),
                "angle": normalize_text(angle_text.strip()),
            })
        hook_patterns = competitor_analyzer.get("winning_hook_patterns")
        avoid_cliches = competitor_analyzer.get("avoid_cliches")
        if not isinstance(hook_patterns, list) or not isinstance(avoid_cliches, list):
            raise ProductionError("Competitor analysis must include hook patterns and cliches to avoid")
        topic = topic_ranker.get("selected_topic")
        angle = topic_ranker.get("angle_summary")
        if not isinstance(topic, str) or not topic.strip() or not isinstance(angle, str) or not angle.strip():
            raise ProductionError("Trend research must include selected_topic and angle_summary")
        topic = normalize_text(topic.strip())
        angle = normalize_text(angle.strip())
        return {
            "selected_topic": topic,
            "angle_summary": angle,
            "trending_angles": normalized_angles,
            "competitor_analysis": {
                "winning_hook_patterns": normalize_strings(hook_patterns),
                "avoid_cliches": normalize_strings(avoid_cliches),
            },
            "video_context": agents.video_discovery_context(topic, gemini_max_attempts=1),
        }


class MockResearchProvider:
    def research(self, niche: str, platform: str, **_options) -> dict:
        topic = f"{niche.strip()} in three useful steps"
        return {
            "selected_topic": topic,
            "angle_summary": (
                "A practical, original explainer that turns the niche into three clear actions "
                "without claiming live trend data."
            ),
            "trending_angles": [
                {"topic": topic, "angle": "A concise step-by-step demonstration."},
                {"topic": f"{niche.strip()} for beginners", "angle": "A common mistake and its fix."},
                {"topic": f"How to improve {niche.strip()}", "angle": "A visible before-and-after result."},
            ],
            "competitor_analysis": {
                "winning_hook_patterns": ["Show a specific outcome quickly", "Open with a clear contrast"],
                "avoid_cliches": ["This one trick", "You will not believe"],
            },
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
        prior_episodes = research.get("prior_episode_summaries") or []
        continuity = ""
        if research.get("narrative_mode") == "episode":
            continuity = (
                "\nEpisode-series continuity is required. Continue the premise and unresolved "
                "thread from these prior episodes without repeating their scripts: "
                f"{json.dumps(prior_episodes[-8:], ensure_ascii=False)}"
            )
        world_consistency = research.get("world_consistency")
        if world_consistency:
            continuity += f"\nPreserve this shared character/world bible: {world_consistency}"
        research_handoff = {
            "trend_scout": research.get("trending_angles", []),
            "competitor_analyzer": research.get("competitor_analysis", {}),
            "topic_ranker": {
                "selected_topic": research.get("selected_topic") or topic,
                "angle_summary": research.get("angle_summary", ""),
            },
        }
        video_context["grounded_summary"] = (
            f"{existing_summary}\nResearch agent handoff: "
            f"{json.dumps(research_handoff, ensure_ascii=False)}{continuity}"
        )
        result = agents.content_script(
            topic,
            platform,
            fallback_topic=research.get("original_brief") or topic,
            hook_max_words=12,
            video_context=video_context,
            gemini_max_attempts=2,
            language=research.get("language", "en-US"),
            genre=research.get("genre", "auto"),
            visual_style=research.get("visual_style", "real_cinematic"),
            format_length=research.get("format_length", "short"),
            world_consistency=continuity.strip() or None,
        )
        script = result["script"]
        if result.get("scripting_diagnostics"):
            script["_scripting_diagnostics"] = result["scripting_diagnostics"]
        return script


class MockScriptProvider:
    def create_script(self, topic: str, platform: str, research: dict) -> dict:
        title, title_was_truncated = _dry_run_title(topic)
        script = {
            "title": title,
            "hook": "Try this simple three-step approach.",
            "seo_title": title,
            "hook_candidates": [
                "Try this simple three-step approach.",
                "Avoid this common beginner mistake.",
                "Start with one clear gardening goal.",
            ],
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
    def render_and_upload(
        self,
        script: dict,
        uploader,
        *,
        on_step: Callable[[str], None] | None = None,
        on_agent: Callable[[str, str, int | None, str | None], None] | None = None,
        visual_style: str = "real_cinematic",
        genre: str = "auto",
        format_length: str = "short",
        animation_mode: str = "auto",
        topic: str = "",
        style_anchor: str = "",
    ) -> dict:
        renderer = media_pipeline.ConfiguredMediaRenderer()
        return renderer.render_with_uploader(
            script,
            uploader,
            on_step=on_step,
            on_agent=on_agent,
            visual_style=visual_style,
            genre=genre,
            format_length=format_length,
            animation_mode=animation_mode,
            topic=topic,
            style_anchor=style_anchor,
        )


class DryRunImageMediaProducer:
    def render_and_upload(self, script: dict, uploader, **_options) -> dict:
        return {
            "status": "simulated_image",
            "media_url": None,
            "reason": "Dry run; no image was generated or uploaded.",
            "dry_run": True,
            "copy": script.get("caption", ""),
            "hashtags": list(script.get("hashtags") or []),
        }


class ConfiguredImageMediaProducer:
    def render_and_upload(
        self,
        script: dict,
        uploader,
        *,
        visual_style: str = "real_cinematic",
        genre: str = "auto",
        format_length: str = "short",
        on_step: Callable[[str], None] | None = None,
        on_agent: Callable[[str, str, int | None, str | None], None] | None = None,
    ) -> dict:
        return media_pipeline.render_image_with_uploader(
            script,
            uploader,
            visual_style=visual_style,
            genre=genre,
            format_length=format_length,
            on_step=on_step,
            on_agent=on_agent,
        )


def _call_provider_with_language(method, *args, language: str):
    parameters = inspect.signature(method).parameters.values()
    supports_language = any(
        parameter.name == "language" or parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in parameters
    )
    if supports_language:
        return method(*args, language=language)
    return method(*args)


def _call_provider_with_options(method, *args, **options):
    parameters = inspect.signature(method).parameters.values()
    accepts_kwargs = any(parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in parameters)
    supported = {
        key: value for key, value in options.items()
        if accepts_kwargs or any(parameter.name == key for parameter in parameters)
    }
    return method(*args, **supported)


def _supported_provider_options(method, options: dict) -> dict:
    parameters = inspect.signature(method).parameters.values()
    if any(parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in parameters):
        return options
    names = {parameter.name for parameter in parameters}
    return {key: value for key, value in options.items() if key in names}


def _validate_public_mp4_url(value: object) -> str:
    if not isinstance(value, str):
        raise ProductionError("Storage provider did not return a media URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or not parsed.path.lower().endswith(".mp4"):
        raise ProductionError("Production requires a direct public HTTPS .mp4 URL")
    return value


def _validate_public_image_url(value: object) -> str:
    if not isinstance(value, str):
        raise ProductionError("Storage provider did not return an image URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or Path(parsed.path).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise ProductionError("Image production requires a direct public HTTPS image URL")
    return value


def run_production(
    niche: str,
    platform: str,
    *,
    dry_run: bool,
    language: str = "en-US",
    post_type: str = "video",
    genre: str = "auto",
    visual_style: str = "real_cinematic",
    format_length: str = "short",
    animation_mode: str = "auto",
    style_anchor: str = "",
    narrative_mode: str = "single",
    episode_summaries: list[dict] | None = None,
    series_id: str | None = None,
    episode_number: int | None = None,
    world_consistency: str | None = None,
    caption: str | None = None,
    hashtags: list[str] | None = None,
    on_stage: Callable[[str], None] | None = None,
    hook_scorer: Callable[[str], int] | None = None,
    on_step: Callable[[str], None] | None = None,
    on_agent: Callable[[str, str, int | None, str | None], None] | None = None,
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
    if post_type not in {"video", "image"}:
        raise ValueError("post_type must be video or image")
    if genre not in {"auto", "cinematic_story", "documentary", "tech_business", "history_mystery", "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom"}:
        raise ValueError("Unsupported genre")
    if visual_style not in media_pipeline.style_presets:
        raise ValueError("Unsupported visual style")
    if animation_mode not in media_pipeline.ANIMATION_MODES:
        raise ValueError("animation_mode must be auto, generative, or stock")
    if format_length not in {"short", "episode", "film"}:
        raise ValueError("Unsupported format length")
    if media_producer is None:
        if post_type == "image":
            media_producer = DryRunImageMediaProducer() if dry_run else ConfiguredImageMediaProducer()
        else:
            media_producer = DryRunMediaProducer() if dry_run else ConfiguredMediaProducer()
    if uploader is None:
        uploader = storage_pipeline.get_uploader(dry_run=dry_run)

    agent_trace = initial_agent_trace()
    trace_by_id = {entry["agent_id"]: entry for entry in agent_trace}

    def report_agent(
        agent_id: str,
        status: str,
        latency_ms: int | None = None,
        detail: str | None = None,
    ) -> None:
        entry = trace_by_id[agent_id]
        entry["status"] = status
        if latency_ms is not None:
            entry["latency_ms"] = latency_ms
        if detail:
            entry["detail"] = detail
        if on_agent is not None:
            on_agent(agent_id, status, entry["latency_ms"], detail)

    def start_agent(agent_id: str) -> float:
        report_agent(agent_id, "running")
        return time.perf_counter()

    def finish_agent(
        agent_id: str,
        started: float,
        status: str = "completed",
        detail: str | None = None,
    ) -> None:
        elapsed = max(0, round((time.perf_counter() - started) * 1000))
        total_latency = int(trace_by_id[agent_id]["latency_ms"]) + elapsed
        report_agent(agent_id, status, total_latency, detail)

    niche = normalize_text(niche)
    language = normalize_text(language)
    style_anchor = style_anchor or media_pipeline.visual_continuity_anchor(
        niche,
        visual_style,
        genre,
    )
    stage("researching")
    research_agents = ("trend_scout", "competitor_analyzer", "topic_ranker")
    research_started = {agent_id: start_agent(agent_id) for agent_id in research_agents}
    try:
        research = _call_provider_with_options(
            research_provider.research,
            niche,
            platform,
            language=language,
            genre=genre,
            visual_style=visual_style,
            format_length=format_length,
        )
        research = normalize_strings(research)
        if not isinstance(research, dict):
            raise ProductionError("Trend research must return a JSON object")
        research["original_brief"] = niche
        research["trending_angles"] = research.get("trending_angles") or []
        research["competitor_analysis"] = research.get("competitor_analysis") or {
            "winning_hook_patterns": [],
            "avoid_cliches": [],
        }
        research["language"] = language
        research["genre"] = genre
        research["visual_style"] = visual_style
        research["animation_mode"] = animation_mode
        research["style_anchor"] = style_anchor
        research["format_length"] = format_length
        research["narrative_mode"] = narrative_mode
        research["prior_episode_summaries"] = list(episode_summaries or [])
        research["world_consistency"] = normalize_text(world_consistency or "")
    except Exception:
        for agent_id, started in research_started.items():
            finish_agent(agent_id, started, "failed")
        raise
    for agent_id, started in research_started.items():
        finish_agent(agent_id, started)
    log.info("production_stage stage=researching event=done")
    if on_step is not None:
        on_step("researching_done")
    selected_topic = research["selected_topic"]
    stage("scripting")
    retries_used = 0
    hook_score = 100
    scripting_diagnostics = []
    for attempt in range(3):
        if on_step is not None:
            on_step("scripting_progress")
        hook_writer_started = start_agent("hook_writer")
        architect_started = start_agent("script_architect")
        try:
            script = _call_provider_with_options(
                script_provider.create_script,
                selected_topic,
                platform,
                research,
                language=language,
                genre=genre,
                visual_style=visual_style,
                format_length=format_length,
                world_consistency=world_consistency,
            )
            script = normalize_strings(script)
            script["language"] = language
            if caption is not None:
                script["caption"] = normalize_text(caption)
            if hashtags:
                script["hashtags"] = list(hashtags)
        except Exception as exc:
            diagnostics = getattr(exc, "scripting_diagnostics", None)
            if not isinstance(diagnostics, list) or not diagnostics:
                diagnostics = [agents.scripting_error_details(exc)]
            detail = json.dumps(diagnostics, ensure_ascii=False)[:1200]
            log.error(
                "production_stage stage=scripting event=failed diagnostics=%s",
                detail,
            )
            finish_agent("hook_writer", hook_writer_started, "failed")
            finish_agent(
                "script_architect",
                architect_started,
                "failed",
                detail=f"Scripting failed: {detail}",
            )
            raise
        script_diagnostics = script.pop("_scripting_diagnostics", [])
        if isinstance(script_diagnostics, list):
            scripting_diagnostics.extend(script_diagnostics)
        recovery_detail = None
        if script_diagnostics:
            recovery_detail = "Recovered from scripting LLM error(s): " + json.dumps(
                script_diagnostics,
                ensure_ascii=False,
            )[:900]
        finish_agent("hook_writer", hook_writer_started)
        finish_agent("script_architect", architect_started, detail=recovery_detail)

        optimizer_started = start_agent("retention_optimizer")
        raw_candidates = script.get("hook_candidates")
        hook_candidates = []
        if isinstance(raw_candidates, list):
            for candidate in raw_candidates:
                if isinstance(candidate, str) and candidate.strip():
                    normalized = normalize_text(candidate.strip())
                    if normalized not in hook_candidates:
                        hook_candidates.append(normalized)
        fallback_hook = script.get("hook")
        if isinstance(fallback_hook, str) and fallback_hook.strip() and fallback_hook not in hook_candidates:
            hook_candidates.insert(0, normalize_text(fallback_hook.strip()))
        hook_candidates = hook_candidates[:3]
        if not hook_candidates:
            hook_candidates = [""]
        scored_hooks = [
            (hook_scorer(candidate) if hook_scorer else 100, candidate)
            for candidate in hook_candidates
        ]
        hook_score, hook = max(scored_hooks, key=lambda candidate: candidate[0])
        script["hook"] = hook
        script["hook_candidates"] = hook_candidates
        script["seo_title"] = script.get("seo_title") or script.get("title", "")
        finish_agent("retention_optimizer", optimizer_started)
        retries_used = attempt
        if hook_score >= HOOK_MINIMUM_SCORE:
            break
    else:
        if hook_score >= HOOK_WARNING_FLOOR:
            warning_detail = (
                f"hook_quality_warning: score {hook_score}/100 is below the preferred "
                f"threshold of {HOOK_MINIMUM_SCORE}/100"
            )
            trace_by_id["retention_optimizer"]["hook_quality_warning"] = True
            report_agent(
                "retention_optimizer",
                "completed",
                detail=warning_detail,
            )
            log.warning(
                "production_stage stage=scripting event=hook_quality_warning "
                "score=%s minimum_score=%s",
                hook_score,
                HOOK_MINIMUM_SCORE,
            )
        else:
            report_agent(
                "retention_optimizer",
                "failed",
                detail=(
                    f"Best hook score {hook_score}/100 is below the minimum threshold "
                    f"{HOOK_MINIMUM_SCORE}/100 and hard rejection floor "
                    f"{HOOK_WARNING_FLOOR}/100 after {retries_used} retries"
                ),
            )
            raise HookValidationError(hook_score, retries_used, agent_trace)
    log.info("production_stage stage=scripting event=done")
    if on_step is not None:
        on_step("scripting_done")
    media_stage = "rendering" if not dry_run else "simulating_media"
    stage(media_stage)
    if post_type == "image":
        report_agent("voiceover_producer", "skipped", detail="Image posts do not generate voiceover")
        report_agent("caption_sync", "completed", detail="Caption and hashtags were prepared for the image handoff")
        render_options = {
            "visual_style": visual_style,
            "genre": genre,
            "format_length": format_length,
            "animation_mode": animation_mode,
            "topic": selected_topic,
            "style_anchor": style_anchor,
            "on_step": on_step,
            "on_agent": on_agent,
        }
        media = media_producer.render_and_upload(
            script,
            uploader,
            **_supported_provider_options(media_producer.render_and_upload, render_options),
        )
        for agent_id in ("scene_director", "brand_compositor"):
            if trace_by_id[agent_id]["status"] == "pending":
                report_agent(agent_id, "skipped", detail="Image rendering was not executed in dry-run mode")
    elif isinstance(media_producer, ConfiguredMediaProducer):
        render_parameters = inspect.signature(media_producer.render_and_upload).parameters.values()
        supports_agent_trace = any(
            parameter.name == "on_agent" or parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in render_parameters
        )
        render_options = {
            "on_step": on_step,
            "genre": genre,
            "format_length": format_length,
            "visual_style": visual_style,
            "animation_mode": animation_mode,
            "topic": selected_topic,
            "style_anchor": style_anchor,
        }
        if supports_agent_trace:
            render_options["on_agent"] = on_agent
        media = media_producer.render_and_upload(
            script,
            uploader,
            **_supported_provider_options(media_producer.render_and_upload, render_options),
        )
    else:
        for agent_id in (
            "voiceover_producer",
            "caption_sync",
            "scene_director",
            "brand_compositor",
        ):
            report_agent(agent_id, "skipped", detail="Media generation is simulated by this producer")
        media = media_producer.render_and_upload(script, uploader)
    log.info("production_stage stage=%s event=done", media_stage)
    media_url = (
        _validate_public_image_url(media.get("media_url"))
        if post_type == "image" and media.get("media_url") is not None
        else _validate_public_mp4_url(media.get("media_url"))
        if post_type == "video"
        else None
    )
    return {
        "selected_topic": selected_topic,
        "angle_summary": research["angle_summary"],
        "research": research,
        "script": script,
        "scripting_diagnostics": scripting_diagnostics,
        "hook_score": hook_score,
        "retries_used": retries_used,
        "agent_trace": [dict(entry) for entry in agent_trace],
        "media": media,
        "media_url": media_url,
        "video_provider": media.get("video_provider"),
        "scene_video_providers": media.get("scene_video_providers", []),
        "provider_errors": media.get("provider_errors", []),
        "post_type": post_type,
        "genre": genre,
        "visual_style": visual_style,
        "style_preset": visual_style,
        "style_anchor": style_anchor or media.get("style_anchor", ""),
        "animation_mode": animation_mode,
        "scenes": media.get("scenes", []),
        "format_length": format_length,
        "narrative_mode": narrative_mode,
        "series_id": series_id,
        "episode_number": episode_number,
        "world_consistency": world_consistency,
    }
