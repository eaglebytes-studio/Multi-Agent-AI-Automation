"""Real outbound calls: Gemini or Groq for the three agents, n8n for automation."""
import json
import logging
import os
import re
import time
from urllib.parse import parse_qs, urlparse

import httpx

import discovery
from text_normalization import normalize_strings, normalize_text

LLM_TIMEOUT = httpx.Timeout(60, connect=10)
N8N_TIMEOUT = httpx.Timeout(30, connect=10)
log = logging.getLogger("agents")

SCRIPT_SHAPE = (
    'Reply with one JSON object only. Include "title" (SEO title under 40 characters), '
    '"seo_title" (search-friendly title under 40 characters), '
    '"hook_candidates" (array of exactly 3 distinct spoken hooks, each no more than 12 words), '
    '"hook" (the strongest 0-3 second hook, no more than 12 words, that opens a specific curiosity loop), '
    '"voiceover" (80-110 words, written as a loopable short-form narration), '
    '"scenes" (array of objects with "visual" (specific vertical 9:16 B-roll prompt), '
    '"voiceover" (scene narration), and "on_screen_caption" (brief readable text)), '
    '"description", "hashtags" (include #Shorts plus 3-5 relevant hashtags), '
    '"pinned_comment", and "caption". Use concise scenes and end with a natural save/share/comment CTA. '
    "Keep claims factual and monetization-friendly; avoid guarantees or unsupported income/health claims."
)


class AgentError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def scripting_error_details(exc: Exception) -> dict:
    message = str(exc)
    upstream_statuses = re.findall(r"\bHTTP\s+(\d{3})\b", message, flags=re.IGNORECASE)
    status_code = int(upstream_statuses[-1]) if upstream_statuses else getattr(exc, "status", None)
    message = re.sub(r"https?://\S+", "[url]", message, flags=re.IGNORECASE)
    message = re.sub(r"(?i)\bBearer\s+\S+", "Bearer [REDACTED]", message)
    message = re.sub(
        r"""(?i)(["']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|authorization|client[_-]?secret|secret|password)["']?\s*[:=]\s*["']?)[^"',\s}]+""",
        r"\1[REDACTED]",
        message,
    )
    snippet = " ".join(message.split())[:320]
    return {
        "status_code": status_code,
        "error_type": type(exc).__name__,
        "snippet": snippet or type(exc).__name__,
    }


def is_transient_scripting_error(exc: Exception) -> bool:
    details = scripting_error_details(exc)
    return (
        details["status_code"] in {429, 502, 503, 504}
        or isinstance(exc, (TimeoutError, httpx.TimeoutException))
        or "timeout" in type(exc).__name__.casefold()
    )


def _extract_json_object(text: str) -> dict:
    cleaned = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    for start, character in enumerate(cleaned):
        if character != "{":
            continue
        depth = 0
        quoted = False
        escaped = False
        for index in range(start, len(cleaned)):
            current = cleaned[index]
            if quoted:
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == '"':
                    quoted = False
                continue
            if current == '"':
                quoted = True
            elif current == "{":
                depth += 1
            elif current == "}":
                depth -= 1
                if depth == 0:
                    try:
                        value = json.loads(cleaned[start:index + 1])
                    except ValueError:
                        break
                    if isinstance(value, dict):
                        return value
                    break
    detail = scripting_error_details(AgentError(
        f"The model did not return valid JSON: {cleaned[:320]}",
    ))
    raise AgentError(
        f"The model did not return valid JSON (status_code={detail['status_code']}; "
        f"error_type=AgentError; snippet={detail['snippet']})",
        502,
    )


def env(name: str) -> str:
    return os.getenv(name, "").strip()


def llm_provider() -> str | None:
    if env("GEMINI_API_KEY"):
        return "gemini"
    return "groq" if env("GROQ_API_KEY") else None


def _post(service: str, url: str, timeout: httpx.Timeout, **kwargs) -> httpx.Response:
    # Messages never include the URL: a webhook URL is itself a secret.
    try:
        response = httpx.post(url, timeout=timeout, **kwargs)
    except httpx.TimeoutException:
        raise AgentError(f"{service} timed out", 504)
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise AgentError(f"{service} request failed: {type(exc).__name__}")
    return response


def _gemini_models() -> list[str]:
    configured = (env("GEMINI_MODEL") or "").removeprefix("models/")
    candidates = [
        configured,
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
    ]
    seen: list[str] = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)
    return seen


def _groq_models() -> list[str]:
    configured = env("GROQ_MODEL")
    candidates = [
        configured,
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    ]
    seen: list[str] = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)
    return seen


def _call_gemini(
    prompt: str,
    *,
    as_json: bool,
    web_search: bool,
    errors: list[str],
    max_attempts: int | None = None,
) -> dict | None:
    api_key = env("GEMINI_API_KEY")
    if not api_key:
        return None

    models = _gemini_models()
    if max_attempts is not None and web_search:
        attempt_order = [(model, True) for model in models] + [(model, False) for model in models]
    else:
        search_modes = [True, False] if web_search else [False]
        attempt_order = [(model, use_search) for model in models for use_search in search_modes]

    attempts = 0
    for model, use_search in attempt_order:
        if max_attempts is not None and attempts >= max_attempts:
            return None
        attempts += 1
        payload: dict = {"contents": [{"parts": [{"text": prompt}]}]}
        if use_search:
            payload["tools"] = [{"google_search": {}}]
        if as_json:
            payload["generationConfig"] = {"responseMimeType": "application/json"}

        response = _post(
            "Gemini",
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            LLM_TIMEOUT,
            headers={"x-goog-api-key": api_key},
            json=payload,
        )
        if response.status_code in (400, 404, 429, 500, 503):
            errors.append(f"gemini/{model}(search={use_search}): HTTP {response.status_code}")
            if (
                response.status_code in (429, 503)
                and max_attempts is not None
                and attempts < max_attempts
            ):
                delay = min(0.5 * attempts, 1.0)
                log.info(
                    "llm_retry provider=gemini model=%s status=%s attempt=%s max_attempts=%s backoff_seconds=%s",
                    model,
                    response.status_code,
                    attempts,
                    max_attempts,
                    delay,
                )
                time.sleep(delay)
            continue
        if not response.is_success:
            raise AgentError(f"Gemini returned HTTP {response.status_code}: {response.text[:500]}")

        try:
            data = response.json()
            candidate = data["candidates"][0]
            text = "".join(
                p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought")
            )
            chunks = candidate.get("groundingMetadata", {}).get("groundingChunks", [])
            sources = [c["web"] for c in chunks if "web" in c]
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            errors.append(f"gemini/{model}(search={use_search}): unusable response")
            continue

        if text and text.strip():
            return {"provider": "gemini", "model": model, "text": text, "sources": sources}
        errors.append(f"gemini/{model}(search={use_search}): empty response")
    return None


def _call_groq(prompt: str, *, as_json: bool, errors: list[str]) -> dict | None:
    api_key = env("GROQ_API_KEY")
    if not api_key:
        return None

    for model in _groq_models():
        payload: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
        if as_json:
            payload["response_format"] = {"type": "json_object"}

        response = _post(
            "Groq",
            "https://api.groq.com/openai/v1/chat/completions",
            LLM_TIMEOUT,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        if response.status_code in (400, 404, 429, 500, 503):
            errors.append(f"groq/{model}: HTTP {response.status_code}")
            continue
        if not response.is_success:
            raise AgentError(f"Groq returned HTTP {response.status_code}: {response.text[:500]}")

        try:
            text = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            errors.append(f"groq/{model}: unusable response")
            continue

        if text and text.strip():
            return {"provider": "groq", "model": model, "text": text, "sources": []}
        errors.append(f"groq/{model}: empty response")
    return None


def call_llm(
    prompt: str,
    *,
    as_json: bool = False,
    web_search: bool = False,
    gemini_max_attempts: int | None = None,
) -> dict:
    if not llm_provider():
        raise AgentError("Set GEMINI_API_KEY or GROQ_API_KEY on the backend", 503)
    if gemini_max_attempts is not None and not 1 <= gemini_max_attempts <= 3:
        raise ValueError("gemini_max_attempts must be between 1 and 3")

    errors: list[str] = []
    gemini_result = _call_gemini(
        prompt,
        as_json=as_json,
        web_search=web_search,
        errors=errors,
        max_attempts=gemini_max_attempts,
    )
    if gemini_result is not None:
        return gemini_result

    groq_result = _call_groq(prompt, as_json=as_json, errors=errors)
    if groq_result is not None:
        return groq_result

    raise AgentError("All LLM providers failed: " + " | ".join(errors[-6:]), 502)


def parse_script(text: str, *, format_length: str = "short") -> dict:
    try:
        script = _extract_json_object(text)
    except AgentError:
        raise
    except (TypeError, ValueError) as exc:
        details = scripting_error_details(exc)
        raise AgentError(
            f"The model did not return valid JSON (status_code=502; "
            f"error_type={details['error_type']}; snippet={details['snippet']})",
            502,
        ) from exc
    script = normalize_strings(script)
    if not isinstance(script, dict) or not isinstance(script.get("scenes"), list) or not script["scenes"]:
        raise AgentError("The model's JSON is missing a title or scenes")

    warnings: list[str] = []
    title = script.get("title")
    if not isinstance(title, str) or not title.strip():
        title = "Quick Short-Form Video"
        warnings.append("title_defaulted")
    title = " ".join(title.split())
    if len(title) >= 40:
        title = title[:39].rstrip()
        warnings.append("title_truncated")
    script["title"] = title

    hook = script.get("hook")
    if not isinstance(hook, str) or not hook.strip():
        hook = f"{title}: see the difference."
        warnings.append("hook_defaulted")
    hook = " ".join(hook.split())
    hook_words = hook.split()
    if len(hook_words) > 12:
        hook = " ".join(hook_words[:12])
        warnings.append("hook_truncated")
    script["hook"] = hook
    script["hook_duration_seconds"] = 3
    raw_hook_candidates = script.get("hook_candidates")
    hook_candidates = []
    if isinstance(raw_hook_candidates, list):
        for candidate in raw_hook_candidates:
            if not isinstance(candidate, str) or not candidate.strip():
                continue
            normalized_candidate = " ".join(candidate.split())
            normalized_candidate = " ".join(normalized_candidate.split()[:12])
            if normalized_candidate not in hook_candidates:
                hook_candidates.append(normalized_candidate)
    if hook not in hook_candidates:
        hook_candidates.insert(0, hook)
    script["hook_candidates"] = hook_candidates[:3]
    seo_title = script.get("seo_title")
    if not isinstance(seo_title, str) or not seo_title.strip():
        seo_title = title
    script["seo_title"] = " ".join(seo_title.split())[:39].rstrip()

    voiceover = script.get("voiceover")
    if not isinstance(voiceover, str) or not voiceover.strip():
        voiceover = " ".join(
            str(scene.get("voiceover", "")).strip()
            for scene in script["scenes"]
            if isinstance(scene, dict) and isinstance(scene.get("voiceover"), str)
        )
    voiceover = " ".join(voiceover.split())
    word_count = len(voiceover.split())
    if word_count < 80:
        voiceover = (
            f"Start with {title}. Show the idea in a clear vertical shot, then demonstrate one practical "
            "step viewers can try today. Keep the scene bright and simple, with readable captions near "
            "the center. Explain why the result matters, point out one common mistake, and show the "
            "improved outcome. Use close-up B-roll to make each action easy to follow. End by returning "
            "to the opening image and repeating its key phrase, creating a smooth loop. Save this guide "
            "and share your result in the comments."
        )
        warnings.append("voiceover_defaulted")
    else:
        max_words = {"short": 110, "episode": 1200, "film": 4000}.get(format_length, 110)
        if word_count > max_words:
            voiceover = " ".join(voiceover.split()[:max_words])
            warnings.append("voiceover_truncated")
    script["voiceover"] = voiceover

    normalized_scenes = []
    for scene in script["scenes"]:
        if not isinstance(scene, dict):
            scene = {}
        visual = scene.get("visual")
        if not isinstance(visual, str) or not visual.strip():
            visual = f"{'Vertical 9:16' if format_length == 'short' else 'Landscape 16:9'} B-roll showing the key idea: {title}."
            warnings.append("visual_defaulted")
        visual = " ".join(visual.split())
        aspect_ratio = "9:16" if format_length == "short" else "16:9"
        visual = re.sub(r"\b(?:9\s*:\s*16|16\s*:\s*9)\b", aspect_ratio, visual)
        orientation = "Vertical" if aspect_ratio == "9:16" else "Landscape"
        visual = re.sub(r"\b(?:Vertical|Landscape)\b", orientation, visual, count=1)
        if aspect_ratio not in visual:
            visual = f"{orientation} {aspect_ratio} B-roll: {visual}"

        scene_voiceover = scene.get("voiceover")
        if not isinstance(scene_voiceover, str) or not scene_voiceover.strip():
            scene_voiceover = voiceover
        scene_voiceover = " ".join(scene_voiceover.split())

        caption = scene.get("on_screen_caption")
        if not isinstance(caption, str) or not caption.strip():
            caption = " ".join(scene_voiceover.split()[:8]) or hook
            warnings.append("on_screen_caption_defaulted")
        caption = " ".join(caption.split())
        if len(caption.split()) > 8:
            caption = " ".join(caption.split()[:8])
            warnings.append("on_screen_caption_truncated")

        normalized_scenes.append({
            **scene,
            "visual": visual,
            "voiceover": scene_voiceover,
            "on_screen_caption": caption,
            "aspect_ratio": aspect_ratio,
        })
    script["scenes"] = normalized_scenes

    description = script.get("description")
    if not isinstance(description, str) or not description.strip():
        description = script.get("caption")
    if not isinstance(description, str) or not description.strip():
        description = f"A quick, practical short-form video about {title}."
        warnings.append("description_defaulted")
    script["description"] = " ".join(description.split())
    script["caption"] = " ".join(str(script.get("caption") or script["description"]).split())

    raw_hashtags = script.get("hashtags")
    hashtags = []
    if isinstance(raw_hashtags, list):
        for tag in raw_hashtags:
            if isinstance(tag, str) and tag.strip():
                normalized = tag.strip()
                if not normalized.startswith("#"):
                    normalized = f"#{normalized}"
                if normalized.lower() != "#shorts" and normalized.lower() not in {
                    item.lower() for item in hashtags
                }:
                    hashtags.append(normalized[:40])
    hashtags = hashtags[:5]
    for default_tag in ("#CreatorTips", "#QuickLearn", "#VideoTips"):
        if len(hashtags) >= 3:
            break
        if default_tag.lower() not in {item.lower() for item in hashtags}:
            hashtags.append(default_tag)
    script["hashtags"] = ["#Shorts", *hashtags]

    pinned_comment = script.get("pinned_comment")
    if not isinstance(pinned_comment, str) or not pinned_comment.strip():
        pinned_comment = "Which tip will you try first? Tell me below."
        warnings.append("pinned_comment_defaulted")
    script["pinned_comment"] = " ".join(pinned_comment.split())
    script["normalization_warnings"] = warnings
    return script


def _grounded_video_items(sources: list[dict], topic: str) -> list[dict]:
    videos = []
    seen = set()
    for source in sources:
        if not isinstance(source, dict):
            continue
        url = source.get("uri") or source.get("url")
        if not isinstance(url, str):
            continue
        try:
            parsed = urlparse(url)
            hostname = (parsed.hostname or "").lower()
        except ValueError:
            continue
        video_id = ""
        if hostname == "youtu.be":
            video_id = parsed.path.strip("/").split("/")[0]
        elif hostname == "youtube.com" or hostname.endswith(".youtube.com"):
            path_parts = [part for part in parsed.path.split("/") if part]
            video_id = (parse_qs(parsed.query).get("v") or [""])[0]
            if not video_id and len(path_parts) > 1 and path_parts[0] == "shorts":
                video_id = path_parts[1]
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,}", video_id) or video_id in seen:
            continue
        seen.add(video_id)
        videos.append({
            "video_id": video_id,
            "title": normalize_text(str(source.get("title", "")).strip()),
            "url": f"https://www.youtube.com/shorts/{video_id}",
            "channel_title": "",
            "views": 0,
            "published_at": None,
            "views_per_hour": 0.0,
            "engagement_ratio": 0.0,
            "velocity_score": 0.0,
            "angle_summary": (
                f"Use the reference only to study broad pacing and hook structure; make an original "
                f"concept for {topic!r} without reusing its wording."
            ),
        })
    return videos


def video_discovery_context(topic: str, *, gemini_max_attempts: int | None = None) -> dict:
    topic = normalize_text(topic)
    try:
        return normalize_strings({
            "source": "youtube_data_api_v3",
            "videos": discovery.discover_youtube_shorts(topic),
            "grounded_summary": "",
        })
    except discovery.DiscoveryError as exc:
        log.info("YouTube Shorts discovery unavailable: %s", exc)
    except Exception:
        log.exception("Unexpected error during YouTube Shorts discovery")

    if not env("GEMINI_API_KEY"):
        return {"source": "unavailable", "videos": [], "grounded_summary": ""}

    try:
        prompt = (
            f"Find recent YouTube Shorts about: {topic}\n"
            "Use Google Search grounding. Identify only video links that appear to be Shorts. "
            "Summarize high-level hook, pacing, and visual patterns; do not reproduce dialogue "
            "or copy titles."
        )
        if gemini_max_attempts is not None:
            fallback = call_llm(
                prompt,
                web_search=True,
                gemini_max_attempts=gemini_max_attempts,
            )
        else:
            fallback = call_llm(prompt, web_search=True)
    except AgentError as exc:
        log.warning("Gemini-grounded Shorts fallback failed: %s", exc)
        return {"source": "unavailable", "videos": [], "grounded_summary": ""}
    except Exception:
        log.exception("Unexpected error during Gemini-grounded Shorts fallback")
        return {"source": "unavailable", "videos": [], "grounded_summary": ""}

    sources = fallback.get("sources", [])
    if not isinstance(sources, list):
        sources = []
    grounded_summary = fallback.get("text", "")
    if not isinstance(grounded_summary, str):
        grounded_summary = ""
    return normalize_strings({
        "source": "gemini_grounding",
        "videos": _grounded_video_items(sources, topic),
        "grounded_summary": grounded_summary,
    })


def deterministic_content_script(
    topic: str,
    platform: str,
    *,
    language: str = "en-US",
    genre: str = "auto",
    visual_style: str = "real_cinematic",
    format_length: str = "short",
) -> dict:
    subject = normalize_text(topic)[:240].strip() or "the creative brief"
    title = f"Understanding {subject}"[:39].rstrip()
    hook_candidates = [
        f"What should you know about {subject}?",
        f"Here is a clearer way to explore {subject}.",
        f"Let us break down {subject} step by step.",
    ]
    beats = (
        f"Begin with the central idea of {subject}. Establish the question, give the audience useful context, and show why this subject deserves a closer look. "
        f"Use a clear opening image and explain the goal in plain language for {platform}.",
        f"Move into the first detail of {subject}. Separate what is known from what still needs context, then connect the detail to a practical example. "
        f"Keep the visual focused, the narration measured, and the explanation appropriate for {genre}.",
        f"Build the next beat around a meaningful contrast in {subject}. Show how the parts connect, point out a common misunderstanding, and clarify the main takeaway. "
        f"Use {visual_style} direction without relying on unsupported claims.",
        f"Bring the explanation of {subject} toward a useful conclusion. Recap the key idea, suggest one reasonable next step, and leave room for the viewer to decide what matters. "
        f"Keep the narration natural in {language} and tailored to {format_length} pacing.",
    )
    target_words = {"short": 80, "episode": 450, "film": 1300}[format_length]
    words = []
    beat_index = 0
    while len(words) < target_words:
        words.extend(beats[beat_index % len(beats)].split())
        beat_index += 1
    voiceover = " ".join(words[:target_words]).rstrip(" ,;:") + "."
    scene_count = {"short": 4, "episode": 6, "film": 8}[format_length]
    voiceover_words = voiceover.split()
    scenes = []
    for index in range(scene_count):
        start = index * len(voiceover_words) // scene_count
        end = (index + 1) * len(voiceover_words) // scene_count
        framing = "vertical 9:16" if format_length == "short" else "landscape 16:9"
        scenes.append({
            "visual": (
                f"Faceless {framing} B-roll for {subject}: establish one clear visual detail, "
                f"using {genre} tone and {visual_style} treatment."
            ),
            "voiceover": " ".join(voiceover_words[start:end]),
            "on_screen_caption": "",
        })
    return parse_script(json.dumps({
        "title": title,
        "seo_title": title,
        "hook": hook_candidates[0],
        "hook_candidates": hook_candidates,
        "voiceover": voiceover,
        "scenes": scenes,
        "description": f"A structured {format_length} explainer about {subject}.",
        "hashtags": ["#Shorts", "#Explainer", "#Learn"],
        "pinned_comment": "What detail would you explore next?",
        "caption": f"Explore the key ideas in {subject}.",
    }), format_length=format_length)


def trend_research(topic: str, platform: str) -> dict:
    topic = normalize_text(topic)
    video_context = video_discovery_context(topic)
    searched = llm_provider() == "gemini"
    result = call_llm(
        f"Research current content trends about: {topic}\nTarget platform: {platform}\n"
        "List up to 6 trends, each with why it matters and one content angle. "
        "When possible, include recent Shorts examples and discuss structure rather than copying wording. "
        "Do not invent statistics.",
        web_search=searched,
    )
    result["live_web"] = bool(result["sources"])
    result["viral_videos"] = video_context["videos"]
    result["video_discovery_source"] = video_context["source"]
    result["grounded_video_summary"] = video_context["grounded_summary"]
    return normalize_strings(result)


def content_script(
    topic: str,
    platform: str,
    *,
    fallback_topic: str | None = None,
    hook_max_words: int | None = None,
    video_context: dict | None = None,
    gemini_max_attempts: int | None = None,
    language: str = "en-US",
    genre: str = "auto",
    visual_style: str = "real_cinematic",
    format_length: str = "short",
    world_consistency: str | None = None,
) -> dict:
    topic = normalize_text(topic)
    language = normalize_text(language)
    hook_guidance = f"The hook must be non-empty and no more than {hook_max_words} words.\n" if hook_max_words else ""
    video_context = video_context or video_discovery_context(topic)
    references = json.dumps(video_context.get("videos", [])[:5], ensure_ascii=False)
    grounded_summary = video_context.get("grounded_summary", "")
    format_guidance = {
        "short": ("30-60 seconds", "80-110 words", "vertical 9:16", "quick hook, brisk beats, concise CTA"),
        "episode": ("3-8 minutes", "450-1000 words", "landscape 16:9", "chaptered explanation, evolving beats, satisfying episode arc"),
        "film": ("10-25+ minutes", "1300-4000 words", "landscape 16:9", "long-form story structure, deliberate act breaks, sustained payoff"),
    }
    if format_length not in format_guidance:
        raise ValueError("Unsupported format length")
    duration, voiceover_words, aspect_ratio, pacing = format_guidance[format_length]
    script_shape = SCRIPT_SHAPE.replace(
        '"voiceover" (80-110 words, written as a loopable short-form narration)',
        f'"voiceover" ({voiceover_words}, appropriate to the selected format)',
    ).replace(
        '"visual" (specific vertical 9:16 B-roll prompt)',
        f'"visual" (specific {aspect_ratio} prompt)',
    )
    genre_direction = {
        "auto": "infer the best tone and audience fit from the topic",
        "cinematic_story": "cinematic story beats, character motivation, and emotional payoff",
        "documentary": "evidence-led explanation, grounded claims, and observational details",
        "tech_business": "clear business context, accurate terminology, and practical implications",
        "history_mystery": "careful historical framing, uncertainty labels, and suspense without fabricated facts",
        "horror_thriller": "non-graphic suspense, atmosphere, and a tense reveal",
        "cartoon_kids": "age-appropriate language, playful pacing, and safe friendly themes",
        "mythology_spiritual": "respectful cultural context and clear distinction between tradition and verified fact",
        "brand_ad": "benefit-led product storytelling without unsupported promises",
        "custom": "follow the user's stated creative requirements",
    }[genre]
    prompt = (
        f"Create a genre-appropriate video package about: {topic}\nTarget platform: {platform}\n"
        f"Genre: {genre} ({genre_direction})\nVisual style: {visual_style}\nFormat: {format_length}, {duration}, {aspect_ratio}\n"
        f"Target narration: {voiceover_words}. Pacing: {pacing}.\n"
        f"Write all audience-facing content in {language}.\n"
        "Act as three coordinated logical roles in one fast JSON pass: hook_writer drafts three "
        "distinct candidate hooks; script_architect builds the scene-by-scene narration and CTA; "
        "retention_optimizer selects a strong, factual hook and supplies SEO metadata. "
        "Use a curiosity-led hook that can be spoken in about 3 seconds. Keep visual prompts "
        f"suitable for {aspect_ratio} framing and adapt tone, lighting, pacing, and shot language "
        "to the genre and visual style. "
        f"{'Shared character/world consistency requirements: ' + world_consistency if world_consistency else ''}"
        "For short videos, loop the final narration back to its opening; for longer formats, build a complete arc. "
        "Use reference videos only to learn high-level hook structure and pacing. Do not copy titles, "
        "dialogue, scene text, exact shot sequences, or claims; invent a distinct concept and wording.\n"
        f"Ranked reference metadata: {references}\n"
        f"Grounded pattern notes: {grounded_summary}\n"
        f"{hook_guidance}"
        f"{script_shape}"
    )
    result = None
    script = None
    diagnostics = []
    for attempt in range(3):
        try:
            if gemini_max_attempts is not None:
                result = call_llm(
                    prompt,
                    as_json=True,
                    gemini_max_attempts=gemini_max_attempts,
                )
            else:
                result = call_llm(prompt, as_json=True)
            script = parse_script(result["text"], format_length=format_length)
            minimum_words = {"short": 80, "episode": 450, "film": 1300}[format_length]
            if len(script["voiceover"].split()) < minimum_words:
                raise AgentError(
                    f"The generated {format_length} narration is too short; expected at least {minimum_words} words"
                )
            break
        except Exception as exc:
            detail = scripting_error_details(exc)
            diagnostics.append(detail)
            retryable = is_transient_scripting_error(exc)
            log.warning(
                "scripting_llm_attempt_failed attempt=%s max_attempts=3 status_code=%s "
                "error_type=%s snippet=%s",
                attempt + 1,
                detail["status_code"],
                detail["error_type"],
                detail["snippet"],
            )
            if retryable and attempt < 2:
                delay = 0.5 * (2 ** attempt)
                time.sleep(delay)
                continue
            if retryable:
                script = deterministic_content_script(
                    fallback_topic or topic,
                    platform,
                    language=language,
                    genre=genre,
                    visual_style=visual_style,
                    format_length=format_length,
                )
                result = {
                    "provider": "deterministic_fallback",
                    "model": None,
                    "text": "",
                    "sources": [],
                }
                log.warning(
                    "scripting_fallback event=used reason=llm_unavailable attempts=%s",
                    len(diagnostics),
                )
                break
            exc.scripting_diagnostics = diagnostics
            raise
    if script is None or result is None:
        raise AgentError("Scripting did not produce a result", 502)
    result["script"] = script
    result["video_discovery"] = video_context
    if diagnostics:
        result["scripting_diagnostics"] = diagnostics
    return normalize_strings(result)


def optimization(platform: str, script_json: str, topic: str) -> dict:
    topic = normalize_text(topic)
    script_json = normalize_strings(script_json)
    if not isinstance(script_json, str):
        script_json = json.dumps(script_json, ensure_ascii=False)
    result = call_llm(
        f"Optimize this {platform} script for retention, hook strength, and engagement.\n"
        f"Topic: {topic}\nCurrent script JSON: {script_json}\n{SCRIPT_SHAPE}",
        as_json=True,
    )
    script = parse_script(result["text"])
    result["script"] = script
    return normalize_strings(result)


def send_to_n8n(payload: dict) -> dict:
    webhook_url = env("N8N_WEBHOOK_URL")
    if not webhook_url:
        raise AgentError("Set N8N_WEBHOOK_URL on the backend to publish", 503)
    response = _post("n8n", webhook_url, N8N_TIMEOUT, json=payload)
    if not response.is_success:
        raise AgentError(f"n8n returned HTTP {response.status_code}: {response.text[:500]}")
    try:
        body = response.json()
    except ValueError:
        body = {"raw": response.text[:500]}
    return {"status": "sent", "http_status": response.status_code, "response": body}


def send_to_activepieces(payload: dict, webhook_url: str) -> dict:
    response = _post("Activepieces webhook", webhook_url, N8N_TIMEOUT, json=payload)
    if not response.is_success:
        raise AgentError(f"Activepieces webhook returned HTTP {response.status_code}: {response.text[:500]}")
    try:
        return response.json()
    except ValueError:
        return {"raw": response.text[:2000]}
