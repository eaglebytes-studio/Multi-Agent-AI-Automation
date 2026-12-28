"""Opt-in adapters for speech, vertical scene images, FFmpeg assembly, and public upload."""
import asyncio
import importlib.util
import logging
import math
import os
import re
import subprocess
import tempfile
import time
from contextlib import contextmanager
from math import isfinite
from pathlib import Path
from typing import Callable, Iterator, Protocol

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

import storage_pipeline
from text_normalization import normalize_text

log = logging.getLogger("media_pipeline")
MEDIA_TIMEOUT_SECONDS = 120
MEDIA_CONNECT_TIMEOUT_SECONDS = 15
MEDIA_TIMEOUT = httpx.Timeout(MEDIA_TIMEOUT_SECONDS, connect=MEDIA_CONNECT_TIMEOUT_SECONDS)
FFMPEG_TIMEOUT_SECONDS = 300
MAX_FFMPEG_TIMEOUT_SECONDS = 1800
FORMAT_DURATION_BOUNDS = {
    "short": (30, 60, 45),
    "episode": (180, 480, 300),
    "film": (600, 1500, 900),
}
VIDEO_FPS = 24
SCENE_TRANSITION_SECONDS = 0.35
TTS_REQUIRED_ENV = (
    "MEDIA_TTS_URL",
    "MEDIA_TTS_API_KEY",
)
VISUAL_REQUIRED_ENV = (
    "MEDIA_VISUAL_URL",
    "MEDIA_VISUAL_API_KEY",
)
VIDEO_GEN_REQUIRED_ENV = (
    "VIDEO_GEN_URL",
    "VIDEO_GEN_API_KEY",
)
COVERR_REQUIRED_ENV = ("COVERR_API_KEY",)
RUNWAY_REQUIRED_ENV = ("RUNWAYML_API_SECRET",)
LEGACY_UPLOAD_REQUIRED_ENV = (
    "MEDIA_UPLOAD_URL",
    "MEDIA_UPLOAD_API_KEY",
)
REQUIRED_ENV = (*TTS_REQUIRED_ENV, *VISUAL_REQUIRED_ENV, *LEGACY_UPLOAD_REQUIRED_ENV)
PEXELS_API_URL = "https://api.pexels.com/v1/search"
UNSPLASH_API_URL = "https://api.unsplash.com/search/photos"
COVERR_API_URL = "https://api.coverr.co/videos"
RUNWAY_API_URL = "https://api.dev.runwayml.com/v1"
RUNWAY_TIMEOUT_SECONDS = 300
RUNWAY_POLL_INTERVAL_SECONDS = 2
ANIMATION_MODES = {"auto", "generative", "stock"}
style_presets = {
    "real_cinematic": {
        "art_direction": "Photorealistic locations, believable materials, and restrained cinematic depth.",
        "camera_motion": "Natural handheld drift, slow push-ins, and motivated tracking.",
        "lighting": "Plausible natural or practical light with controlled contrast.",
        "negative_terms": ["illustration", "unmotivated camera movement", "unreadable text", "logos"],
    },
    "3d_animated": {
        "art_direction": "Polished 3D CGI, coherent geometry, tactile materials, and consistent scale.",
        "camera_motion": "Smooth dolly, orbit, and parallax moves that preserve spatial continuity.",
        "lighting": "Cinematic key and rim lighting with stable reflections and soft volumetrics.",
        "negative_terms": ["flickering geometry", "inconsistent materials", "flat cutout motion", "text", "logos"],
    },
    "2d_cartoon": {
        "art_direction": "Clean 2D illustration, readable silhouettes, deliberate shape language, and stable linework.",
        "camera_motion": "Layered parallax, gentle pans, and purposeful animated accents.",
        "lighting": "Consistent illustrated shading and clear color separation.",
        "negative_terms": ["photorealism", "line wobble", "style drift", "unintended text", "logos"],
    },
    "motion_graphic": {
        "art_direction": "Editorial motion graphics, precise vector forms, and typography-safe negative space.",
        "camera_motion": "Composed pans, scale transitions, and controlled layer movement.",
        "lighting": "Graphic color fields with crisp highlights and minimal simulated bloom.",
        "negative_terms": ["photographic clutter", "unreadable typography", "jitter", "logos"],
    },
    "anime": {
        "art_direction": "Expressive anime-inspired character design, intentional line weight, and cinematic backgrounds.",
        "camera_motion": "Dynamic but legible tracking, held compositions, and selective speed accents.",
        "lighting": "Clear cel shading with consistent highlights and atmospheric depth.",
        "negative_terms": ["anatomy drift", "inconsistent character design", "flicker", "text", "logos"],
    },
    "mythic": {
        "art_direction": "Original mythic visual language, monumental environments, symbolic motifs, and coherent world design.",
        "camera_motion": "Measured reveals, sweeping establishing moves, and deliberate subject tracking.",
        "lighting": "Atmospheric source light, layered haze, and consistent color symbolism.",
        "negative_terms": ["unrequested named characters", "inconsistent costume design", "flicker", "text", "logos"],
    },
    "sci_fi": {
        "art_direction": "Original speculative technology, coherent industrial design, and scale-aware environments.",
        "camera_motion": "Precise tracking, slow reveals, and stable parallax through layered spaces.",
        "lighting": "Controlled emissive accents, practical sources, and readable shadow detail.",
        "negative_terms": ["random interface text", "inconsistent technology", "flicker", "logos"],
    },
    "noir": {
        "art_direction": "High-contrast noir composition, graphic silhouettes, and restrained period-neutral details.",
        "camera_motion": "Slow lateral tracks, deliberate push-ins, and composed reveals.",
        "lighting": "Directional low-key light, defined shadow shapes, and selective highlights.",
        "negative_terms": ["flat lighting", "unmotivated color shifts", "flicker", "text", "logos"],
    },
    "documentary": {
        "art_direction": "Observational real-world imagery, credible details, and naturalistic composition.",
        "camera_motion": "Subtle handheld movement and straightforward subject-following shots.",
        "lighting": "Available-light realism with restrained correction.",
        "negative_terms": ["fantastical elements", "staged-looking action", "unreadable text", "logos"],
    },
}
EDGE_VOICES = {
    "en-US": "en-US-AriaNeural",
    "hi-IN": "hi-IN-SwaraNeural",
    "bn-IN": "bn-IN-TanishaaNeural",
    "es-ES": "es-ES-ElviraNeural",
    "fr-FR": "fr-FR-DeniseNeural",
    "pt-BR": "pt-BR-FranciscaNeural",
}
WATERMARK_POSITIONS = {
    "top-right": ("W-w-48", "48"),
    "top-left": ("48", "48"),
    "bottom-left": ("48", "H-h-48"),
    "bottom-right": ("W-w-48", "H-h-48"),
}
WATERMARK_DEFAULT_PATH = Path(__file__).resolve().parent / "assets" / "eaglebytes-logo-dark.png"
EAGLEBYTES_WATERMARK_TEXT = "Eaglebytes"


class MediaPipelineError(Exception):
    """Raised when a configured media provider fails or returns unusable data."""

    def __init__(
        self,
        message: str,
        *,
        stage: str | None = None,
        scenes: list[dict] | None = None,
        provider_errors: list[dict] | None = None,
    ):
        super().__init__(message)
        self.stage = stage
        self.scenes = scenes
        self.provider_errors = provider_errors


class RenderResult(Protocol):
    status: str
    media_url: str | None
    reason: str | None


class MediaRenderer(Protocol):
    def render(self, script: dict) -> dict: ...


@contextmanager
def _tracked_stage(stage: str, on_step: Callable[[str], None] | None) -> Iterator[None]:
    started = time.monotonic()
    timeout_seconds = MEDIA_TIMEOUT_SECONDS
    try:
        if on_step:
            on_step(f"{stage}_start")
        timeout_seconds = ffmpeg_timeout_seconds() if stage == "ffmpeg" else MEDIA_TIMEOUT_SECONDS
        log.info("media_stage stage=%s event=start timeout_seconds=%s", stage, timeout_seconds)
        yield
    except Exception as exc:
        root_error = exc
        while root_error.__cause__ is not None:
            root_error = root_error.__cause__
        if isinstance(root_error, subprocess.TimeoutExpired) or "timeout" in type(root_error).__name__.lower():
            detail = "timeout"
        elif isinstance(root_error, subprocess.CalledProcessError):
            detail = f"exit_code={root_error.returncode}"
        elif isinstance(exc, MediaPipelineError):
            detail = str(exc)
        else:
            detail = type(root_error).__name__
        log.error(
            "media_stage stage=%s event=failed error=%s duration_ms=%s timeout_seconds=%s",
            stage,
            detail,
            round((time.monotonic() - started) * 1000),
            timeout_seconds,
        )
        if isinstance(exc, MediaPipelineError) and exc.stage == stage:
            raise
        raise MediaPipelineError(f"{stage} failed ({detail})", stage=stage) from exc
    else:
        log.info(
            "media_stage stage=%s event=done duration_ms=%s",
            stage,
            round((time.monotonic() - started) * 1000),
        )
        if on_step:
            on_step(f"{stage}_done")


@contextmanager
def _tracked_agent(
    agent_id: str,
    on_agent: Callable[[str, str, int | None, str | None], None] | None,
    *,
    include_error_detail: bool = False,
) -> Iterator[None]:
    started = time.monotonic()
    if on_agent:
        on_agent(agent_id, "running", None, None)
    try:
        yield
    except Exception as exc:
        if on_agent:
            detail = (
                _stderr_tail(str(exc))
                if include_error_detail and isinstance(exc, MediaPipelineError)
                else None
            )
            on_agent(
                agent_id,
                "failed",
                round((time.monotonic() - started) * 1000),
                detail,
            )
        raise
    else:
        if on_agent:
            on_agent(agent_id, "completed", round((time.monotonic() - started) * 1000), None)


def _has_env(names: tuple[str, ...]) -> bool:
    return all(os.getenv(name, "").strip() for name in names)


def edge_tts_is_configured() -> bool:
    return (
        os.getenv("TTS_PROVIDER", "").strip().lower() == "edge"
        and importlib.util.find_spec("edge_tts") is not None
    )


def tts_provider() -> str | None:
    if _has_env(TTS_REQUIRED_ENV):
        return "http"
    if edge_tts_is_configured():
        return "edge"
    return None


def default_language() -> str:
    configured_voice = os.getenv("TTS_EDGE_VOICE", "").strip()
    language = "-".join(configured_voice.split("-")[:2])
    return language if language in EDGE_VOICES else "en-US"


def edge_voice_for_language(language: str) -> str:
    if language not in EDGE_VOICES:
        raise MediaPipelineError("Unsupported voiceover language", stage="tts")
    configured_voice = os.getenv("TTS_EDGE_VOICE", "").strip()
    if configured_voice.startswith(f"{language}-"):
        return configured_voice
    return EDGE_VOICES[language]


def tts_is_configured() -> bool:
    return tts_provider() is not None


def pexels_is_configured() -> bool:
    return bool(os.getenv("PEXELS_API_KEY", "").strip())


def unsplash_is_configured() -> bool:
    return bool(os.getenv("UNSPLASH_ACCESS_KEY", "").strip())


def visual_provider() -> str | None:
    selected_video_provider = configured_video_provider()
    if selected_video_provider:
        return selected_video_provider
    if video_gen_is_configured():
        return "video_gen"
    if _has_env(VISUAL_REQUIRED_ENV):
        return "http"
    if pexels_is_configured():
        return "pexels"
    if unsplash_is_configured():
        return "unsplash"
    return None


def visuals_are_configured() -> bool:
    return visual_provider() in {"coverr", "runway", "video_gen", "http", "pexels", "unsplash"}


def image_visual_provider() -> str | None:
    if _has_env(VISUAL_REQUIRED_ENV):
        return "http"
    if pexels_is_configured():
        return "pexels"
    if unsplash_is_configured():
        return "unsplash"
    return None


def video_gen_is_configured() -> bool:
    return _has_env(VIDEO_GEN_REQUIRED_ENV)


def coverr_is_configured() -> bool:
    return _has_env(COVERR_REQUIRED_ENV)


def runway_is_configured() -> bool:
    return _has_env(RUNWAY_REQUIRED_ENV)


def runway_fallback_enabled() -> bool:
    configured = os.getenv("VIDEO_PROVIDER", "auto").strip().lower() or "auto"
    if configured in {"auto", "coverr"} and runway_is_configured():
        return True
    return os.getenv("RUNWAY_FALLBACK", "").strip().lower() in {"1", "true", "yes", "on"}


def resolve_animation_mode(animation_mode: str, visual_style: str, genre: str) -> str:
    if animation_mode not in ANIMATION_MODES:
        raise MediaPipelineError("animation_mode must be auto, generative, or stock", stage="visuals")
    if visual_style not in style_presets:
        raise MediaPipelineError("Unsupported visual style", stage="visuals")
    if animation_mode != "auto":
        return animation_mode
    narrative_genres = {
        "cinematic_story", "history_mystery", "horror_thriller",
        "cartoon_kids", "mythology_spiritual", "brand_ad",
    }
    if visual_style in {"real_cinematic", "documentary"} and genre not in narrative_genres:
        return "stock"
    return "generative"


def visual_continuity_anchor(topic: str, visual_style: str, genre: str) -> str:
    preset = style_presets.get(visual_style)
    if preset is None:
        raise MediaPipelineError("Unsupported visual style", stage="visuals")
    subject = normalize_text(topic) or "the requested subject"
    return (
        f"Shared visual anchor for every scene: {subject}. Keep the same world, recurring "
        f"subject design, palette, materials, and visual grammar. Art direction: "
        f"{preset['art_direction']} Genre: {genre}."
    )


def configured_video_provider() -> str | None:
    configured = os.getenv("VIDEO_PROVIDER", "auto").strip().lower() or "auto"
    if configured not in {"auto", "coverr", "runway"}:
        raise MediaPipelineError("VIDEO_PROVIDER must be auto, coverr, or runway", stage="visuals")
    if configured == "coverr":
        if coverr_is_configured():
            return "coverr"
        return "runway" if runway_is_configured() else None
    if configured == "runway":
        return "runway" if runway_is_configured() else None
    if coverr_is_configured():
        return "coverr"
    if runway_is_configured():
        return "runway"
    return None


def is_configured() -> bool:
    return (
        tts_is_configured()
        and visual_provider() is not None
        and storage_pipeline.is_configured()
    )


def _headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def _download(url: str, destination: Path) -> None:
    if not url.startswith("https://"):
        raise MediaPipelineError("Media provider returned a non-HTTPS asset URL")
    bytes_written = 0
    status_code = None
    try:
        with httpx.stream("GET", url, timeout=MEDIA_TIMEOUT) as response:
            status_code = response.status_code
            response.raise_for_status()
            with destination.open("wb") as asset_file:
                for chunk in response.iter_bytes():
                    asset_file.write(chunk)
                    bytes_written += len(chunk)
    except (httpx.HTTPError, OSError) as exc:
        try:
            destination.unlink()
        except FileNotFoundError:
            pass
        raise MediaPipelineError(f"Media asset download failed ({type(exc).__name__})") from exc
    if not bytes_written:
        destination.unlink(missing_ok=True)
        status_detail = f" (HTTP {status_code})" if status_code is not None else ""
        raise MediaPipelineError(f"Media asset download returned an empty asset{status_detail}")


def _stock_photo_query(prompt: str) -> str:
    prompt = normalize_text(prompt)
    terms = [
        term for term in prompt.replace("9:16", "").replace("/", " ").split()
        if term.lower() not in {"vertical", "portrait", "b-roll", "shot", "scene", "cinematic"}
    ]
    query = ""
    for term in terms[:12]:
        candidate = f"{query} {term}".strip()
        if len(candidate) > 100:
            break
        query = candidate
    return query or "nature"


def _broaden_stock_photo_query(prompt: str) -> str:
    subject = normalize_text(prompt).split("Genre direction:", 1)[0]
    subject = re.sub(r"^\s*scene\s*:\s*", "", subject, flags=re.IGNORECASE)
    subject = re.split(r"[.!?;,:]", subject, maxsplit=1)[0]
    ignored_terms = {
        "scene", "faceless", "vertical", "portrait", "composition", "show",
        "hands", "objects", "over", "shoulder", "views", "environment",
        "visible", "face", "direct", "readable", "text", "logos", "broll",
        "cinematic", "natural", "lighting", "realistic", "materials",
        "restrained", "depth", "field", "format",
    }
    keywords = []
    for term in re.findall(r"[A-Za-z0-9]+", subject.casefold()):
        if len(term) > 2 and term not in ignored_terms and term not in keywords:
            keywords.append(term)
        if len(keywords) == 4:
            break
    return " ".join(keywords) or _stock_photo_query(prompt)


def _write_visual_fallback_frame(destination: Path, format_length: str) -> None:
    width, height = output_video_dimensions(format_length)
    image = Image.new("RGB", (width, height), (8, 10, 17))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        blend = y / max(1, height - 1)
        color = (
            round(8 + 8 * blend),
            round(10 + 9 * blend),
            round(17 + 20 * blend),
        )
        draw.line((0, y, width, y), fill=color)
    draw.ellipse(
        (round(width * 0.2), round(height * 0.28), round(width * 0.8), round(height * 0.72)),
        fill=(17, 26, 43),
    )
    # The final FFmpeg compositor applies the single Eaglebytes watermark pass.
    image.save(destination, format="JPEG", quality=88, optimize=True)


def visual_style_prompt(
    prompt: str,
    visual_style: str,
    *,
    genre: str = "auto",
    format_length: str = "short",
    faceless: bool = True,
    visual_anchor: str | None = None,
) -> str:
    preset = style_presets.get(visual_style)
    if preset is None:
        raise MediaPipelineError("Unsupported visual style", stage="visuals")
    if genre not in {"auto", "cinematic_story", "documentary", "tech_business", "history_mystery", "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom"}:
        raise MediaPipelineError("Unsupported genre", stage="visuals")
    if format_length not in {"short", "episode", "film"}:
        raise MediaPipelineError("Unsupported format length", stage="visuals")
    aspect_ratio = "9:16" if format_length == "short" else "16:9"
    genre_direction = {
        "auto": "Choose visual language that best fits the subject and audience.",
        "cinematic_story": "Story-driven cinematic framing, motivated lighting, and expressive composition.",
        "documentary": "Grounded observational framing, natural light, and credible real-world details.",
        "tech_business": "Clean modern environments, precise product details, and polished professional lighting.",
        "history_mystery": "Period-aware artifacts, atmospheric shadows, and historically grounded details.",
        "horror_thriller": "Suspenseful low-key lighting and unsettling but non-graphic imagery.",
        "cartoon_kids": "Friendly playful shapes, bright colors, and age-appropriate non-threatening imagery.",
        "mythology_spiritual": "Respectful symbolic imagery, rich atmosphere, and culturally considerate details.",
        "brand_ad": "Product-forward composition, clean premium lighting, and clear brand-safe negative space.",
        "custom": "Follow the specific visual direction in the scene prompt.",
    }[genre]
    framing = (
        "Faceless vertical composition: show hands, objects, over-the-shoulder views from behind, "
        "or environments; no visible face, no direct portrait, and no readable text."
        if faceless
        else "No readable text or logos."
    )
    length_direction = "Fast visual beats for short-form" if format_length == "short" else "Composed for sustained landscape storytelling"
    anchor = f" {normalize_text(visual_anchor)}" if visual_anchor else ""
    negative_terms = ", ".join(preset["negative_terms"])
    return (
        f"Scene: {normalize_text(prompt)} Genre direction: {genre_direction} "
        f"Art direction: {preset['art_direction']} Camera motion: {preset['camera_motion']} "
        f"Lighting: {preset['lighting']} Avoid: {negative_terms}. "
        f"Format: {aspect_ratio}. {length_direction}. {framing}{anchor}"
    )


def target_duration_seconds(format_length: str, narration_word_count: int) -> int:
    if format_length not in FORMAT_DURATION_BOUNDS:
        raise MediaPipelineError("Unsupported format length", stage="visuals")
    minimum, maximum, default = FORMAT_DURATION_BOUNDS[format_length]
    if format_length == "short" and narration_word_count < 65:
        return default
    estimated = math.ceil(max(0, narration_word_count) * 60 / 130)
    return min(maximum, max(minimum, estimated))


def output_video_dimensions(format_length: str) -> tuple[int, int]:
    if format_length not in {"short", "episode", "film"}:
        raise MediaPipelineError("Unsupported format length", stage="ffmpeg")
    if format_length != "short":
        return 1920, 1080

    raw_width = os.getenv("VIDEO_WIDTH", "").strip()
    raw_height = os.getenv("VIDEO_HEIGHT", "").strip()
    if not raw_width and not raw_height:
        return 720, 1280
    if not raw_width or not raw_height:
        raise MediaPipelineError(
            "VIDEO_WIDTH and VIDEO_HEIGHT must both be configured",
            stage="ffmpeg",
        )
    try:
        width, height = int(raw_width), int(raw_height)
    except ValueError as exc:
        raise MediaPipelineError(
            "VIDEO_WIDTH and VIDEO_HEIGHT must be valid 9:16 dimensions",
            stage="ffmpeg",
        ) from exc
    if (
        width < 2
        or height < 2
        or width > 1080
        or height > 1920
        or width % 2
        or height % 2
        or width * 16 != height * 9
    ):
        raise MediaPipelineError(
            "VIDEO_WIDTH and VIDEO_HEIGHT must be even 9:16 dimensions no larger than 1080x1920",
            stage="ffmpeg",
        )
    return width, height


def _image_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for font_path in (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ):
        if font_path.is_file():
            return ImageFont.truetype(str(font_path), size=size)
    return ImageFont.load_default()


def _wrap_image_text(text: str, draw: ImageDraw.ImageDraw, font, max_width: int) -> list[str]:
    lines = []
    current = ""
    for word in normalize_text(text).split():
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _composite_image_post(
    source_path: Path,
    output_path: Path,
    script: dict,
    *,
    visual_style: str,
) -> None:
    if visual_style not in style_presets:
        raise MediaPipelineError("Unsupported visual style", stage="image_composite")
    try:
        with Image.open(source_path) as source:
            canvas = ImageOps.fit(
                source.convert("RGB"),
                (1080, 1350),
                method=Image.Resampling.LANCZOS,
            )
        contrast = 1.1 if visual_style in {
            "3d_animated", "2d_cartoon", "motion_graphic", "anime", "mythic", "sci_fi", "noir",
        } else 1.04
        saturation = 1.2 if visual_style in {
            "3d_animated", "2d_cartoon", "anime", "mythic", "sci_fi",
        } else 1.08
        canvas = ImageEnhance.Contrast(canvas).enhance(contrast)
        canvas = ImageEnhance.Color(canvas).enhance(saturation).convert("RGBA")
        gradient = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gradient_draw = ImageDraw.Draw(gradient)
        for y in range(760, canvas.height):
            alpha = min(190, round((y - 760) * 0.42))
            gradient_draw.line((0, y, canvas.width, y), fill=(4, 5, 10, alpha))
        canvas = Image.alpha_composite(canvas, gradient)
        draw = ImageDraw.Draw(canvas)
        title = normalize_text(script.get("caption") or script.get("title") or "A practical guide")
        font = _image_font(64)
        lines = _wrap_image_text(title, draw, font, 920)[:4]
        line_height = max(72, draw.textbbox((0, 0), "Ag", font=font)[3] + 14)
        y = 900
        for line in lines:
            box = draw.textbbox((0, 0), line, font=font, stroke_width=2)
            x = (canvas.width - (box[2] - box[0])) // 2
            draw.text(
                (x, y),
                line,
                font=font,
                fill=(255, 255, 255, 255),
                stroke_width=3,
                stroke_fill=(0, 0, 0, 210),
            )
            y += line_height

        logo_path = _configured_watermark_path()
        if logo_path is not None:
            with Image.open(logo_path) as logo_source:
                logo = logo_source.convert("RGBA")
            target_width = 180
            target_height = max(1, round(logo.height * target_width / logo.width))
            logo = logo.resize((target_width, target_height), Image.Resampling.LANCZOS)
            alpha = logo.getchannel("A").point(lambda value: round(value * 0.82))
            logo.putalpha(alpha)
            canvas.alpha_composite(logo, (canvas.width - target_width - 42, 38))
        else:
            watermark_font = _image_font(34)
            draw.text(
                (canvas.width - 250, 44),
                EAGLEBYTES_WATERMARK_TEXT,
                font=watermark_font,
                fill=(255, 255, 255, 220),
                stroke_width=2,
                stroke_fill=(0, 0, 0, 160),
            )
        canvas.convert("RGB").save(output_path, format="PNG", optimize=True)
    except (OSError, ValueError) as exc:
        raise MediaPipelineError(
            f"Image composition failed ({type(exc).__name__})",
            stage="image_composite",
        ) from exc


def _download_unsplash_photo(
    prompt: str,
    destination: Path,
    *,
    on_heartbeat: Callable[[], None] | None = None,
    format_length: str = "short",
) -> dict:
    api_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    if not api_key:
        raise MediaPipelineError("Configure UNSPLASH_ACCESS_KEY for stock visuals")

    headers = {"Authorization": f"Client-ID {api_key}"}
    full_query = normalize_text(prompt)
    broad_query = _broaden_stock_photo_query(prompt)
    search_attempts = (
        (full_query, "portrait"),
        (broad_query, "portrait"),
        (broad_query, None),
    )
    fallback_events = []
    photo = None
    for attempt_index, (query, orientation) in enumerate(search_attempts):
        params = {"query": query, "per_page": 10}
        if orientation:
            params["orientation"] = orientation
        try:
            if on_heartbeat:
                on_heartbeat()
            response = httpx.get(
                UNSPLASH_API_URL,
                headers=headers,
                params=params,
                timeout=MEDIA_TIMEOUT,
            )
            response.raise_for_status()
            results = response.json()
            if on_heartbeat:
                on_heartbeat()
        except (httpx.HTTPError, ValueError) as exc:
            fallback_events.append(f"search attempt {attempt_index + 1} failed ({type(exc).__name__})")
            continue

        photos = results.get("results") if isinstance(results, dict) else None
        valid_photos = [
            item for item in photos
            if isinstance(item, dict)
            and isinstance(item.get("width"), int)
            and isinstance(item.get("height"), int)
            and item["width"] > 0
            and item["height"] > 0
        ] if isinstance(photos, list) else []
        portrait_photos = [
            item for item in valid_photos
            if item["height"] >= item["width"]
        ]
        if portrait_photos:
            photo = max(portrait_photos, key=lambda item: item["width"] * item["height"])
            if attempt_index:
                fallback_events.append(
                    "recovered with a broadened portrait search"
                    if orientation
                    else "recovered with an unrestricted search"
                )
            break
        fallback_events.append(
            f"portrait search attempt {attempt_index + 1} returned no portrait images"
            if orientation
            else "unrestricted search returned no portrait images"
        )
        if attempt_index == len(search_attempts) - 1 and valid_photos:
            photo = max(valid_photos, key=lambda item: item["width"] * item["height"])
            fallback_events.append("using a landscape or square image with FFmpeg crop and motion")

    def use_fallback_frame(reason: str) -> dict:
        destination.unlink(missing_ok=True)
        _write_visual_fallback_frame(destination, format_length)
        log.warning("visual_fallback provider=unsplash reason=%s", reason)
        return {"visual_fallback": True, "reason": reason}

    if photo is None:
        reason = "; ".join(fallback_events) or "Unsplash returned no usable photos"
        return use_fallback_frame(reason)

    urls = photo.get("urls")
    links = photo.get("links")
    asset_url = None
    if isinstance(urls, dict):
        asset_url = urls.get("regular") or urls.get("small")
    download_location = links.get("download_location") if isinstance(links, dict) else None
    if not isinstance(asset_url, str) or not asset_url.startswith("https://"):
        return use_fallback_frame("selected Unsplash result omitted a public HTTPS image URL")
    if not isinstance(download_location, str) or not download_location.startswith("https://"):
        return use_fallback_frame("selected Unsplash result omitted its download tracking URL")

    try:
        if on_heartbeat:
            on_heartbeat()
        download_response = httpx.get(download_location, headers=headers, timeout=MEDIA_TIMEOUT)
        download_response.raise_for_status()
        if on_heartbeat:
            on_heartbeat()
        if on_heartbeat:
            on_heartbeat()
        _download(asset_url, destination)
        if on_heartbeat:
            on_heartbeat()
        if not destination.stat().st_size:
            raise MediaPipelineError("Unsplash photo download returned an empty image")
    except (httpx.HTTPError, MediaPipelineError, ValueError) as exc:
        reason = f"Unsplash asset retrieval failed ({type(exc).__name__})"
        if fallback_events:
            reason = f"{'; '.join(fallback_events)}; {reason}"
        return use_fallback_frame(reason)

    if fallback_events:
        reason = "; ".join(fallback_events)
        log.warning("visual_fallback provider=unsplash reason=%s", reason)
        return {"visual_fallback": True, "reason": reason}
    return {"visual_fallback": False, "reason": None}


def _download_pexels_photo(prompt: str, destination: Path) -> None:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key:
        raise MediaPipelineError("Configure PEXELS_API_KEY for stock visuals")

    try:
        response = httpx.get(
            PEXELS_API_URL,
            headers={"Authorization": api_key},
            params={"query": _stock_photo_query(prompt), "orientation": "portrait", "per_page": 10},
            timeout=MEDIA_TIMEOUT,
        )
        response.raise_for_status()
        results = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise MediaPipelineError(f"Pexels photo search failed ({type(exc).__name__})") from exc

    photos = results.get("photos") if isinstance(results, dict) else None
    if not isinstance(photos, list):
        raise MediaPipelineError("Pexels photo search returned invalid results")
    portrait_photos = [
        photo for photo in photos
        if isinstance(photo, dict)
        and isinstance(photo.get("width"), int)
        and isinstance(photo.get("height"), int)
        and photo["height"] >= photo["width"]
    ]
    if not portrait_photos:
        raise MediaPipelineError("Pexels photo search returned no portrait images")

    photo = max(portrait_photos, key=lambda item: item["width"] * item["height"])
    sources = photo.get("src")
    asset_url = None
    if isinstance(sources, dict):
        asset_url = sources.get("portrait") or sources.get("large2x") or sources.get("large")
    if not isinstance(asset_url, str) or not asset_url.startswith("https://"):
        raise MediaPipelineError("Pexels photo result omitted a public HTTPS image URL")
    _download(asset_url, destination)
    if not destination.stat().st_size:
        raise MediaPipelineError("Pexels photo download returned an empty image")


def _coverr_video_url(
    payload: object,
    topic_keywords: set[str],
) -> tuple[str | None, str]:
    if not isinstance(payload, dict):
        return None, "returned an invalid response"
    entries = next(
        (payload.get(key) for key in ("hits", "videos", "results") if isinstance(payload.get(key), list)),
        None,
    )
    if entries is None and isinstance(payload.get("data"), dict):
        data = payload["data"]
        entries = next(
            (data.get(key) for key in ("hits", "videos", "results") if isinstance(data.get(key), list)),
            None,
        )
    if not isinstance(entries, list):
        return None, "response omitted its video list"
    if not entries:
        return None, "returned no video clips"
    valid_urls = 0
    for entry in entries:
        urls = entry.get("urls") if isinstance(entry, dict) else None
        if not isinstance(urls, dict):
            continue
        asset_url = next(
            (
                urls.get(key) for key in ("mp4", "mp4_preview")
                if isinstance(urls.get(key), str) and urls.get(key).startswith("https://")
            ),
            None,
        )
        if not asset_url:
            continue
        valid_urls += 1
        metadata_values = []
        if isinstance(entry, dict):
            for key in ("title", "name", "description", "category"):
                value = entry.get(key)
                if isinstance(value, str):
                    metadata_values.append(value)
            for key in ("tags", "keywords"):
                values = entry.get(key)
                if isinstance(values, str):
                    metadata_values.append(values)
                elif isinstance(values, list):
                    for value in values:
                        if isinstance(value, str):
                            metadata_values.append(value)
                        elif isinstance(value, dict):
                            metadata_values.extend(
                                str(value[field])
                                for field in ("name", "title", "slug")
                                if isinstance(value.get(field), str)
                            )
        metadata_terms = {
            term.casefold()
            for value in metadata_values
            for term in re.findall(r"[A-Za-z0-9]{3,}", normalize_text(value))
        }
        matching_terms = topic_keywords & metadata_terms
        required_matches = min(2, len(topic_keywords))
        if required_matches and len(matching_terms) >= required_matches:
            return asset_url, ""
    if not valid_urls:
        return None, "results contained no valid HTTPS MP4 URLs"
    if not topic_keywords:
        return None, "results could not be checked against topic keywords"
    keywords = ", ".join(sorted(topic_keywords))
    return None, f"returned no clips matching topic keywords ({keywords})"


def _video_provider_error(provider: str, exc: Exception) -> str:
    root_error = exc
    while root_error.__cause__ is not None:
        root_error = root_error.__cause__
    if isinstance(root_error, httpx.HTTPStatusError):
        response = root_error.response
        detail = response.text.strip()[:300] or response.reason_phrase
        return f"{provider} HTTP {response.status_code}: {detail}"
    detail = str(root_error).strip() or str(exc).strip()
    return f"{provider} {type(root_error).__name__}: {detail[:300]}"


def _download_coverr_video(
    prompt: str,
    destination: Path,
    *,
    topic: str = "",
    on_heartbeat: Callable[[], None] | None = None,
) -> tuple[bool, list[str]]:
    api_key = os.getenv("COVERR_API_KEY", "").strip()
    if not api_key:
        return False, ["COVERR_API_KEY is not configured"]
    scene_terms = _broaden_stock_photo_query(prompt).split()
    topic_terms = _broaden_stock_photo_query(topic).split() if topic.strip() else []
    topic_keywords = set(dict.fromkeys(scene_terms + topic_terms))
    query = " ".join(dict.fromkeys(scene_terms + topic_terms))[:100].strip()
    attempts = (
        {"query": query, "urls": "true", "page_size": 5, "filter": "is_vertical:true"},
        {"query": query, "urls": "true", "page_size": 5},
    )
    provider_errors = []
    asset_url = None
    for attempt_index, params in enumerate(attempts):
        response = None
        try:
            if on_heartbeat:
                on_heartbeat()
            response = httpx.get(
                COVERR_API_URL,
                headers={"x-api-key": api_key},
                params=params,
                timeout=MEDIA_TIMEOUT,
            )
            response.raise_for_status()
            asset_url, empty_reason = _coverr_video_url(response.json(), topic_keywords)
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            reason = _video_provider_error("coverr", exc)
            if response is not None and isinstance(exc, (ValueError, TypeError)):
                reason = f"HTTP {response.status_code}: {reason}"
            provider_errors.append(reason)
            break
        if asset_url:
            break
        provider_errors.append(
            f"HTTP {response.status_code}: "
            f"{'vertical' if attempt_index == 0 else 'unfiltered'} search {empty_reason}"
        )
    if not asset_url:
        return False, provider_errors
    try:
        if on_heartbeat:
            on_heartbeat()
        _download(asset_url, destination)
        if on_heartbeat:
            on_heartbeat()
        return True, provider_errors
    except (httpx.HTTPError, MediaPipelineError, OSError, ValueError, TypeError) as exc:
        destination.unlink(missing_ok=True)
        provider_errors.append(_video_provider_error("coverr", exc))
        return False, provider_errors


def _runway_video_url(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    output = payload.get("output")
    candidates = output if isinstance(output, list) else [output]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.startswith("https://"):
            return candidate
        if isinstance(candidate, dict):
            url = candidate.get("url") or candidate.get("video_url")
            if isinstance(url, str) and url.startswith("https://"):
                return url
    return None


def _download_runway_video(
    prompt: str,
    destination: Path,
    *,
    on_heartbeat: Callable[[], None] | None = None,
) -> tuple[bool, str | None]:
    api_key = os.getenv("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return False, "RUNWAYML_API_SECRET is not configured"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "X-Runway-Version": "2024-11-06",
        "Content-Type": "application/json",
    }
    last_response = None
    try:
        response = httpx.post(
            f"{RUNWAY_API_URL}/text_to_video",
            headers=headers,
            json={
                "model": "gen4_turbo",
                "promptText": normalize_text(prompt),
                "ratio": "720:1280",
                "duration": 5,
            },
            timeout=MEDIA_TIMEOUT,
        )
        last_response = response
        response.raise_for_status()
        task = response.json()
        task_id = task.get("id") if isinstance(task, dict) else None
        if not isinstance(task_id, str) or not task_id:
            raise MediaPipelineError(
                f"HTTP {response.status_code}: Runway response omitted the task id"
            )

        deadline = time.monotonic() + RUNWAY_TIMEOUT_SECONDS
        task_url = f"{RUNWAY_API_URL}/tasks/{task_id}"
        while True:
            if on_heartbeat:
                on_heartbeat()
            if time.monotonic() >= deadline:
                status_detail = (
                    f" after HTTP {last_response.status_code}"
                    if last_response is not None
                    else ""
                )
                raise MediaPipelineError(f"Runway video generation timed out{status_detail}")
            task_response = httpx.get(task_url, headers=headers, timeout=MEDIA_TIMEOUT)
            last_response = task_response
            task_response.raise_for_status()
            task = task_response.json()
            status = task.get("status") if isinstance(task, dict) else None
            if status == "SUCCEEDED":
                asset_url = _runway_video_url(task)
                if not asset_url:
                    raise MediaPipelineError(
                        f"HTTP {task_response.status_code}: "
                        "Runway completed without a downloadable video URL"
                    )
                _download(asset_url, destination)
                return True, None
            if status in {"FAILED", "CANCELED"}:
                failure = task.get("failure") or task.get("failureCode") or "unknown error"
                raise MediaPipelineError(
                    f"HTTP {task_response.status_code}: Runway task status {status} "
                    f"({str(failure)[:160]})"
                )
            time.sleep(RUNWAY_POLL_INTERVAL_SECONDS)
    except (httpx.HTTPError, MediaPipelineError, ValueError, TypeError) as exc:
        destination.unlink(missing_ok=True)
        reason = _video_provider_error("runway", exc)
        if last_response is not None and isinstance(exc, (ValueError, TypeError)):
            reason = f"HTTP {last_response.status_code}: {reason}"
        return False, reason


def _download_fallback_visual(
    provider: str,
    prompt: str,
    destination: Path,
    *,
    on_heartbeat: Callable[[], None] | None,
    format_length: str,
) -> dict:
    if provider == "pexels":
        _download_pexels_photo(prompt, destination)
        return {"visual_fallback": True, "reason": "video provider returned no clip; using Pexels image"}
    if provider == "unsplash":
        return _download_unsplash_photo(
            prompt,
            destination,
            on_heartbeat=on_heartbeat,
            format_length=format_length,
        )
    if provider == "http":
        _post_asset(
            os.getenv("MEDIA_VISUAL_URL", "").strip(),
            os.getenv("MEDIA_VISUAL_API_KEY", "").strip(),
            {"prompt": prompt, "aspect_ratio": "9:16" if format_length == "short" else "16:9", "format": "png"},
            destination,
            url_field="image_url",
        )
        return {"visual_fallback": True, "reason": "video provider returned no clip; using image adapter"}
    raise MediaPipelineError("No image fallback provider is configured", stage="visuals")


def _render_edge_tts(text: str, destination: Path, language: str | None = None) -> None:
    try:
        import aiohttp
        import edge_tts
        from edge_tts.exceptions import EdgeTTSException
    except ImportError as exc:
        raise MediaPipelineError("Install the edge-tts dependency to use TTS_PROVIDER=edge") from exc

    voice = edge_voice_for_language(language or default_language())
    communicate = edge_tts.Communicate(
        text,
        voice,
        connect_timeout=MEDIA_CONNECT_TIMEOUT_SECONDS,
        receive_timeout=MEDIA_TIMEOUT_SECONDS,
        max_retries=2,
        retry_delay=1,
    )
    try:
        asyncio.run(asyncio.wait_for(communicate.save(str(destination)), timeout=MEDIA_TIMEOUT.read))
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, EdgeTTSException) as exc:
        destination.unlink(missing_ok=True)
        raise MediaPipelineError(f"Edge TTS request failed ({type(exc).__name__})") from exc
    if not destination.is_file() or not destination.stat().st_size:
        destination.unlink(missing_ok=True)
        raise MediaPipelineError("Edge TTS returned an empty audio file")


def _post_asset(
    endpoint: str,
    api_key: str,
    payload: dict,
    destination: Path,
    *,
    url_field: str,
) -> None:
    asset_url = None
    bytes_written = 0
    try:
        with httpx.stream(
            "POST",
            endpoint,
            headers=_headers(api_key),
            json=payload,
            timeout=MEDIA_TIMEOUT,
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "application/json" in content_type:
                try:
                    asset_url = response.json()[url_field]
                except (ValueError, KeyError, TypeError) as exc:
                    raise MediaPipelineError(f"Media provider response omitted {url_field}") from exc
                if not isinstance(asset_url, str):
                    raise MediaPipelineError(f"Media provider response has invalid {url_field}")
            else:
                with destination.open("wb") as asset_file:
                    for chunk in response.iter_bytes():
                        asset_file.write(chunk)
                        bytes_written += len(chunk)
    except (httpx.HTTPError, OSError) as exc:
        raise MediaPipelineError(f"Media provider request failed ({type(exc).__name__})") from exc

    if asset_url is not None:
        _download(asset_url, destination)
    elif not bytes_written:
        raise MediaPipelineError("Media provider returned an empty asset")


def _timestamp(seconds: float) -> str:
    whole_ms = max(0, round(seconds * 1000))
    hours, remainder = divmod(whole_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def write_captions(script: dict, path: Path, scene_duration: float) -> None:
    entries = []
    scenes = script.get("scenes", [])
    if not scenes:
        path.write_text("", encoding="utf-8")
        return
    clip_duration = scene_duration + (
        SCENE_TRANSITION_SECONDS * (len(scenes) - 1) / len(scenes)
    )
    scene_step = clip_duration - SCENE_TRANSITION_SECONDS
    cue_number = 1
    for scene_index, scene in enumerate(scenes):
        source_text = scene.get("on_screen_caption") or scene.get("voiceover", "")
        words = normalize_text(str(source_text)).split()
        if not words:
            continue
        chunks = []
        remaining = list(words)
        while remaining:
            chunk_size = len(remaining) if len(remaining) <= 4 else 3
            chunks.append(" ".join(remaining[:chunk_size]))
            remaining = remaining[chunk_size:]

        start = scene_index * scene_step
        end = scene_duration * len(scenes) if scene_index == len(scenes) - 1 else (scene_index + 1) * scene_step
        chunk_duration = max(0, end - start) / len(chunks)
        for chunk_index, caption in enumerate(chunks):
            cue_start = start + chunk_index * chunk_duration
            cue_end = end if chunk_index == len(chunks) - 1 else start + (chunk_index + 1) * chunk_duration
            entries.append(
                f"{cue_number}\n{_timestamp(cue_start)} --> {_timestamp(cue_end)}\n{caption}\n"
            )
            cue_number += 1
    path.write_text("\n".join(entries), encoding="utf-8")


def _filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def _escape_filter_text(value: str) -> str:
    return (
        " ".join(normalize_text(value).split())
        .replace("\\", "\\\\")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace("%", "%%")
        .replace(",", r"\,")
    )


def _watermark_position(value: str | None) -> str:
    position = (value or os.getenv("WATERMARK_POSITION", "") or "top-right").strip().lower()
    if position not in WATERMARK_POSITIONS:
        raise MediaPipelineError("WATERMARK_POSITION must be top-right, top-left, bottom-left, or bottom-right")
    return position


def _watermark_opacity(value: float | None) -> float:
    raw = value if value is not None else os.getenv("WATERMARK_OPACITY", "") or "0.8"
    try:
        opacity = float(raw)
    except (TypeError, ValueError) as exc:
        raise MediaPipelineError("WATERMARK_OPACITY must be a number between 0 and 1") from exc
    if not isfinite(opacity) or not 0 <= opacity <= 1:
        raise MediaPipelineError("WATERMARK_OPACITY must be a number between 0 and 1")
    return opacity


def ffmpeg_timeout_seconds() -> int:
    raw = os.getenv("FFMPEG_TIMEOUT_SECONDS", "").strip()
    if not raw:
        seconds = FFMPEG_TIMEOUT_SECONDS
    else:
        try:
            seconds = int(raw)
        except ValueError as exc:
            raise MediaPipelineError(
                "FFMPEG_TIMEOUT_SECONDS must be an integer between 1 and 1800",
                stage="ffmpeg",
            ) from exc
    if not 1 <= seconds <= MAX_FFMPEG_TIMEOUT_SECONDS:
        raise MediaPipelineError(
            "FFMPEG_TIMEOUT_SECONDS must be an integer between 1 and 1800",
            stage="ffmpeg",
        )
    try:
        stale_seconds = int(os.getenv("PRODUCTION_JOB_STALE_SECONDS", "").strip() or "600")
    except ValueError as exc:
        raise MediaPipelineError(
            "PRODUCTION_JOB_STALE_SECONDS must be an integer",
            stage="ffmpeg",
        ) from exc
    if seconds >= stale_seconds:
        raise MediaPipelineError(
            "FFMPEG_TIMEOUT_SECONDS must be shorter than PRODUCTION_JOB_STALE_SECONDS",
            stage="ffmpeg",
        )
    return seconds


def _stderr_tail(stderr: str | bytes | None, limit: int = 1200) -> str:
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    if not stderr:
        return ""
    return " ".join(stderr.split())[-limit:]


def _ffmpeg_failure_detail(exc: subprocess.CalledProcessError | subprocess.TimeoutExpired) -> str:
    if isinstance(exc, subprocess.TimeoutExpired):
        detail = "timeout"
        stderr = exc.stderr or exc.output
    else:
        detail = f"exit_code={exc.returncode}"
        stderr = exc.stderr
    tail = _stderr_tail(stderr)
    return f"{detail}, stderr_tail={tail}" if tail else detail


def _run_ffmpeg(command: list[str], timeout_seconds: int, *, image_overlay: bool) -> None:
    started = time.monotonic()
    try:
        subprocess.run(
            command,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        log.error(
            "ffmpeg_attempt event=failed elapsed_seconds=%.2f timeout_seconds=%s "
            "image_overlay=%s error=%s",
            time.monotonic() - started,
            timeout_seconds,
            image_overlay,
            _ffmpeg_failure_detail(exc),
        )
        raise
    log.info(
        "ffmpeg_attempt event=done elapsed_seconds=%.2f timeout_seconds=%s image_overlay=%s",
        time.monotonic() - started,
        timeout_seconds,
        image_overlay,
    )


def _configured_watermark_path() -> Path | None:
    return WATERMARK_DEFAULT_PATH if WATERMARK_DEFAULT_PATH.is_file() else None


def build_ffmpeg_command(
    image_paths: list[Path],
    audio_path: Path,
    captions_path: Path,
    output_path: Path,
    *,
    ffmpeg_bin: str = "ffmpeg",
    scene_duration: float = 6,
    visual_style: str = "real_cinematic",
    format_length: str = "short",
    watermark_image_path: Path | None = None,
    watermark_position: str | None = None,
    watermark_opacity: float | None = None,
) -> list[str]:
    if not image_paths:
        raise ValueError("At least one scene image is required")
    if scene_duration <= 0 or not isfinite(scene_duration):
        raise MediaPipelineError("Scene duration must be a positive finite number", stage="ffmpeg")
    if visual_style not in style_presets:
        raise MediaPipelineError("Unsupported visual style", stage="ffmpeg")
    if format_length not in {"short", "episode", "film"}:
        raise MediaPipelineError("Unsupported format length", stage="ffmpeg")
    if watermark_image_path is not None:
        if watermark_image_path.expanduser().resolve() != WATERMARK_DEFAULT_PATH.resolve():
            watermark_image_path = None
        else:
            watermark_image_path = WATERMARK_DEFAULT_PATH
    command = [ffmpeg_bin, "-y"]
    for image_path in image_paths:
        if image_path.suffix.lower() in {".mp4", ".mov", ".webm"}:
            command.extend(["-stream_loop", "-1", "-i", str(image_path)])
        else:
            command.extend(["-loop", "1", "-framerate", "1", "-t", "1", "-i", str(image_path)])
    audio_index = len(image_paths)
    command.extend(["-i", str(audio_path)])
    if watermark_image_path is not None:
        command.extend(["-loop", "1", "-framerate", "1", "-i", str(watermark_image_path)])

    scene_count = len(image_paths)
    clip_duration = scene_duration + (
        SCENE_TRANSITION_SECONDS * (scene_count - 1) / scene_count
    )
    frame_count = max(1, math.ceil(clip_duration * VIDEO_FPS))
    width, height = output_video_dimensions(format_length)
    grades = {
        "real_cinematic": ("eq=contrast=1.04:saturation=1.08", 0.08),
        "3d_animated": ("eq=contrast=1.1:saturation=1.2", 0.06),
        "2d_cartoon": ("eq=contrast=1.16:saturation=1.28", 0.05),
        "motion_graphic": ("eq=contrast=1.12:saturation=1.12", 0.04),
        "anime": ("eq=contrast=1.14:saturation=1.22", 0.05),
        "mythic": ("eq=contrast=1.1:saturation=1.18", 0.06),
        "sci_fi": ("eq=contrast=1.12:saturation=1.16", 0.05),
        "noir": ("eq=contrast=1.2:saturation=0.78", 0.04),
        "documentary": ("eq=contrast=1.03:saturation=1.04", 0.08),
    }
    grade, motion_amount = grades[visual_style]
    filters = []
    for index, image_path in enumerate(image_paths):
        source = f"[{index}:v]"
        normalized = (
            f"{source}scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},{grade},setsar=1"
        )
        if image_path.suffix.lower() in {".mp4", ".mov", ".webm"}:
            filters.append(
                f"{normalized},fps={VIDEO_FPS},trim=duration={clip_duration:.6f},"
                f"setpts=PTS-STARTPTS[v{index}]"
            )
        else:
            zoom_in = index % 2 == 0
            zoom = (
                f"min(1+{motion_amount:g},1+{motion_amount:g}*on/{frame_count})"
                if zoom_in
                else f"max(1,1+{motion_amount:g}-{motion_amount:g}*on/{frame_count})"
            )
            pan_direction = 1 if index % 2 == 0 else -1
            pan = (
                f"(iw-iw/zoom)*0.5+{pan_direction}*(iw-iw/zoom)*0.25*on/{frame_count}"
            )
            filters.append(
                f"{normalized},zoompan=z='{zoom}':x='{pan}':"
                f"y='(ih-ih/zoom)*0.5':d={frame_count}:"
                f"s={width}x{height}:fps={VIDEO_FPS},trim=duration={clip_duration:.6f},"
                f"setpts=PTS-STARTPTS[v{index}]"
            )

    scene_step = clip_duration - SCENE_TRANSITION_SECONDS
    current_label = "v0"
    for index in range(1, scene_count):
        next_label = "base" if index == scene_count - 1 else f"xfade{index}"
        offset = index * scene_step
        transition = "fade" if index % 2 else "smoothleft"
        filters.append(
            f"[{current_label}][v{index}]xfade=transition={transition}:"
            f"duration={SCENE_TRANSITION_SECONDS}:offset={offset:.6f}[{next_label}]"
        )
        current_label = next_label
    if scene_count == 1:
        filters.append("[v0]null[base]")
    subtitle_style = (
        "FontName=Arial,FontSize=50,Bold=1,PrimaryColour=&H00FFFFFF&,"
        "OutlineColour=&H00000000&,BorderStyle=1,Outline=4,Shadow=2,"
        "Alignment=2,MarginV=520"
    )
    filters.append(
        f"[{current_label if scene_count > 1 else 'base'}]subtitles='{_filter_path(captions_path)}':"
        f"force_style='{subtitle_style}'[captioned]"
    )
    position = "top-right"
    opacity = _watermark_opacity(watermark_opacity)
    if watermark_image_path is not None:
        x, y = WATERMARK_POSITIONS[position]
        watermark_index = audio_index + 1
        filters.append(
            f"[{watermark_index}:v]scale=220:-1:flags=fast_bilinear,format=rgba,"
            f"colorchannelmixer=aa={opacity:g}[watermark]"
        )
        filters.append(
            f"[captioned][watermark]overlay=x={x}:y={y}:shortest=1[video]"
        )
    else:
        text_positions = {
            "top-right": ("w-text_w-48", "48"),
            "top-left": ("48", "48"),
            "bottom-left": ("48", "h-text_h-48"),
            "bottom-right": ("w-text_w-48", "h-text_h-48"),
        }
        x, y = text_positions[position]
        filters.append(
            f"[captioned]drawtext=text='{_escape_filter_text(EAGLEBYTES_WATERMARK_TEXT)}':"
            f"fontcolor=white@{opacity:g}:fontsize=42:borderw=2:"
            f"bordercolor=black@0.45:x={x}:y={y}[video]"
        )
    command.extend([
        "-filter_complex_threads", "1",
        "-filter_complex", ";".join(filters),
        "-map", "[video]",
        "-map", f"{audio_index}:a:0",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "27",
        "-tune", "fastdecode",
        "-threads", "1",
    ])
    if format_length == "short":
        command.extend([
            "-maxrate", "2500k",
            "-bufsize", "5000k",
        ])
    command.extend([
        "-pix_fmt", "yuv420p",
        "-r", str(VIDEO_FPS),
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        str(output_path),
    ])
    return command


class DryRunRenderer:
    def render(self, script: dict) -> dict:
        return {
            "status": "ready_for_media",
            "media_url": None,
            "reason": "Media providers are not fully configured; no rendering or upload was attempted.",
            "dry_run": True,
            "scene_count": len(script.get("scenes", [])),
        }


class ConfiguredMediaRenderer:
    def render(self, script: dict) -> dict:
        return self.render_with_uploader(script, storage_pipeline.get_uploader())

    def render_with_uploader(
        self,
        script: dict,
        uploader,
        *,
        dry_run: bool = False,
        on_step: Callable[[str], None] | None = None,
        on_agent: Callable[[str, str, int | None, str | None], None] | None = None,
        visual_style: str = "real_cinematic",
        genre: str = "auto",
        format_length: str = "short",
        animation_mode: str = "auto",
        topic: str = "",
        style_anchor: str = "",
    ) -> dict:
        selected_tts = tts_provider()
        selected_visual = visual_provider()
        if selected_tts is None:
            raise MediaPipelineError("Configure TTS before rendering")
        if visual_style not in style_presets:
            raise MediaPipelineError("Unsupported visual style", stage="visuals")
        if genre not in {"auto", "cinematic_story", "documentary", "tech_business", "history_mystery", "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom"}:
            raise MediaPipelineError("Unsupported genre", stage="visuals")
        if format_length not in {"short", "episode", "film"}:
            raise MediaPipelineError("Unsupported format length", stage="visuals")
        effective_mode = resolve_animation_mode(animation_mode, visual_style, genre)
        if selected_visual is None and image_visual_provider() is None:
            log.warning("No visual source is configured; using the branded dark-frame fallback")

        tts_url = os.getenv("MEDIA_TTS_URL", "").strip()
        tts_key = os.getenv("MEDIA_TTS_API_KEY", "").strip()
        visual_url = os.getenv("MEDIA_VISUAL_URL", "").strip()
        visual_key = os.getenv("MEDIA_VISUAL_API_KEY", "").strip()
        video_gen_url = os.getenv("VIDEO_GEN_URL", "").strip()
        video_gen_key = os.getenv("VIDEO_GEN_API_KEY", "").strip()
        ffmpeg_bin = os.getenv("FFMPEG_BIN", "ffmpeg").strip() or "ffmpeg"

        with tempfile.TemporaryDirectory(prefix="shorts-media-") as workdir:
            folder = Path(workdir)
            audio_path = folder / ("voiceover.mp3" if selected_tts == "edge" else "voiceover.wav")
            with _tracked_stage("tts", on_step), _tracked_agent("voiceover_producer", on_agent):
                if selected_tts == "edge":
                    _render_edge_tts(
                        normalize_text(script["voiceover"]),
                        audio_path,
                        script.get("language", default_language()),
                    )
                else:
                    _post_asset(
                        tts_url,
                        tts_key,
                        {"text": normalize_text(script["voiceover"]), "format": "wav"},
                        audio_path,
                        url_field="audio_url",
                    )

            scenes = script["scenes"]
            visual_anchor = style_anchor or visual_continuity_anchor(
                topic or script.get("title", ""),
                visual_style,
                genre,
            )
            target_duration = target_duration_seconds(format_length, len(script["voiceover"].split()))
            generate_per_scene = animation_mode == "generative" or (
                animation_mode == "auto" and effective_mode == "generative"
            )
            render_scenes = scenes
            if generate_per_scene:
                scene_count = max(len(scenes), math.ceil(target_duration / 5))
                render_scenes = [
                    {
                        **scenes[index % len(scenes)],
                        "_source_scene": index % len(scenes) + 1,
                        "_shot_variant": index // len(scenes) + 1,
                    }
                    for index in range(scene_count)
                ]
            scene_duration = target_duration / len(render_scenes)
            if generate_per_scene and not 3 <= scene_duration <= 6:
                raise MediaPipelineError(
                    "Generative scene count cannot fit the 3–6 second duration limit",
                    stage="visuals",
                )
            image_paths = []
            visual_fallback_reasons = []
            scene_video_providers = []
            scene_results = []
            provider_errors = []
            with _tracked_stage("visuals", on_step), _tracked_agent("scene_director", on_agent):
                visuals_heartbeat = (
                    (lambda: on_step("visuals_progress"))
                    if on_step
                    else None
                )
                for index, scene in enumerate(render_scenes, 1):
                    scene_errors = []
                    if on_step:
                        on_step("visuals_progress")
                    source_scene = scene.get("_source_scene", index)
                    shot_variant = scene.get("_shot_variant", 1)
                    scene_description = scene["visual"]
                    if shot_variant > 1:
                        scene_description += (
                            f" Distinct camera take {shot_variant}: use a new composition "
                            "and motivated camera movement while preserving the same scene."
                        )
                    visual_prompt = visual_style_prompt(
                        scene_description,
                        visual_style,
                        genre=genre,
                        format_length=format_length,
                        visual_anchor=visual_anchor,
                    )
                    scene_provider = None
                    if animation_mode in ANIMATION_MODES:
                        image_path = folder / f"scene-{index:02}.mp4"
                        video_downloaded = False
                        should_try_coverr = (
                            animation_mode == "stock"
                            or (animation_mode == "auto" and effective_mode == "stock")
                        )
                        should_try_runway = (
                            animation_mode == "generative"
                            or (animation_mode == "auto" and effective_mode == "generative")
                            or (animation_mode == "auto" and effective_mode == "stock")
                        )
                        legacy_video_gen = (
                            animation_mode == "auto"
                            and selected_visual == "video_gen"
                            and not coverr_is_configured()
                            and not runway_is_configured()
                        )
                        if legacy_video_gen:
                            try:
                                _post_asset(
                                    video_gen_url,
                                    video_gen_key,
                                    {
                                        "prompt": visual_prompt,
                                        "aspect_ratio": "9:16" if format_length == "short" else "16:9",
                                        "format": "mp4",
                                        "duration_seconds": scene_duration,
                                    },
                                    image_path,
                                    url_field="video_url",
                                )
                                video_downloaded = True
                                scene_provider = "video_gen"
                            except (MediaPipelineError, httpx.HTTPError, OSError) as exc:
                                reason = f"{type(exc).__name__}: {exc}"
                                scene_errors.append({
                                    "scene": index,
                                    "provider": "video_gen",
                                    "reason": reason,
                                })
                                provider_errors.append(scene_errors[-1])
                                log.warning(
                                    "scene_visual scene=%02d provider=video_gen status=failed reason=%s",
                                    index,
                                    reason[:600],
                                )
                        elif should_try_coverr:
                            if not coverr_is_configured():
                                reason = "COVERR_API_KEY is not configured"
                                scene_errors.append({"scene": index, "provider": "coverr", "reason": reason})
                                provider_errors.append(scene_errors[-1])
                                log.warning(
                                    "scene_visual scene=%02d provider=coverr status=unconfigured reason=%s",
                                    index,
                                    reason,
                                )
                            else:
                                video_downloaded, coverr_errors = _download_coverr_video(
                                    visual_prompt,
                                    image_path,
                                    topic=topic or script.get("title", ""),
                                    on_heartbeat=visuals_heartbeat,
                                )
                                for reason in coverr_errors:
                                    provider_error = {
                                        "scene": index,
                                        "provider": "coverr",
                                        "reason": reason,
                                    }
                                    scene_errors.append(provider_error)
                                    provider_errors.append(provider_error)
                                    log.warning(
                                        "scene_visual scene=%02d provider=coverr status=%s reason=%s",
                                        index,
                                        "empty" if "returned no video clips" in reason else "failed",
                                        reason,
                                    )
                                if video_downloaded:
                                    scene_provider = "coverr"
                        if not video_downloaded and should_try_runway:
                            if not runway_is_configured():
                                reason = "RUNWAYML_API_SECRET is not configured"
                                scene_errors.append({"scene": index, "provider": "runway", "reason": reason})
                                provider_errors.append(scene_errors[-1])
                                log.warning(
                                    "scene_visual scene=%02d provider=runway status=unconfigured reason=%s",
                                    index,
                                    reason,
                                )
                            else:
                                video_downloaded, runway_error = _download_runway_video(
                                    visual_prompt,
                                    image_path,
                                    on_heartbeat=visuals_heartbeat,
                                )
                                if runway_error:
                                    scene_error = {
                                        "scene": index,
                                        "provider": "runway",
                                        "reason": runway_error,
                                    }
                                    scene_errors.append(scene_error)
                                    provider_errors.append(scene_error)
                                    log.warning(
                                        "scene_visual scene=%02d provider=runway status=failed reason=%s",
                                        index,
                                        runway_error,
                                    )
                                if video_downloaded:
                                    scene_provider = "runway"

                        if not video_downloaded:
                            if animation_mode == "generative":
                                reason = (
                                    "; ".join(error["reason"] for error in scene_errors)
                                    or "Runway returned no video clip"
                                )
                                scene_result = {
                                    "scene": index,
                                    "source_scene": source_scene,
                                    "provider": "runway",
                                    "error": reason,
                                    "prompt_used": visual_prompt,
                                }
                                if not any(
                                    error.get("provider") == "runway"
                                    for error in scene_errors
                                ):
                                    provider_errors.append({
                                        "scene": index,
                                        "provider": "runway",
                                        "reason": reason,
                                    })
                                raise MediaPipelineError(
                                    f"generative scene {index} failed: {reason}",
                                    stage="visuals",
                                    scenes=[*scene_results, scene_result],
                                    provider_errors=provider_errors,
                                )
                            fallback_provider = image_visual_provider()
                            extension = ".jpg" if fallback_provider in {"pexels", "unsplash"} else ".png"
                            image_path = folder / f"scene-{index:02}{extension}"
                            fallback_reason = (
                                f"{animation_mode} mode produced no matching video clip; "
                                f"falling back to {fallback_provider or 'dark frame'}"
                            )
                            if scene_errors:
                                fallback_reason += "; " + "; ".join(
                                    error["reason"] for error in scene_errors
                                )
                            if fallback_provider:
                                try:
                                    visual_result = _download_fallback_visual(
                                        fallback_provider,
                                        visual_prompt,
                                        image_path,
                                        on_heartbeat=visuals_heartbeat,
                                        format_length=format_length,
                                    )
                                    if visual_result.get("visual_fallback"):
                                        fallback_reason = str(
                                            visual_result.get("reason") or fallback_reason
                                        )
                                except (MediaPipelineError, httpx.HTTPError, OSError) as exc:
                                    image_path.unlink(missing_ok=True)
                                    fallback_reason += f"; image fallback failed ({type(exc).__name__})"
                                    _write_visual_fallback_frame(image_path, format_length)
                            else:
                                _write_visual_fallback_frame(image_path, format_length)
                            visual_fallback_reasons.append(fallback_reason)
                            scene_provider = "image_fallback"
                            log.warning(
                                "scene_visual scene=%02d provider=image_fallback status=used reason=%s",
                                index,
                                fallback_reason[:600],
                            )
                        else:
                            log.info(
                                "scene_visual scene=%02d provider=%s status=used",
                                index,
                                scene_provider,
                            )
                    else:
                        fallback_provider = image_visual_provider()
                        extension = ".jpg" if fallback_provider in {"pexels", "unsplash"} else ".png"
                        image_path = folder / f"scene-{index:02}{extension}"
                        fallback_reason = "no matching video provider was configured; using "
                        fallback_reason += fallback_provider or "the branded dark frame"
                        if fallback_provider == "pexels":
                            _download_pexels_photo(visual_prompt, image_path)
                        elif fallback_provider == "unsplash":
                            visual_result = _download_unsplash_photo(
                                visual_prompt,
                                image_path,
                                on_heartbeat=visuals_heartbeat,
                                format_length=format_length,
                            )
                            if visual_result.get("visual_fallback") and on_agent:
                                visual_fallback_reasons.append(
                                    str(visual_result.get("reason") or "stock visual fallback used")
                                )
                                fallback_reason = str(
                                    visual_result.get("reason") or fallback_reason
                                )
                        elif fallback_provider == "http":
                            _post_asset(
                                visual_url,
                                visual_key,
                                {
                                    "prompt": visual_prompt,
                                    "aspect_ratio": "9:16" if format_length == "short" else "16:9",
                                    "format": "png",
                                    "duration_seconds": scene_duration,
                                },
                                image_path,
                                url_field="image_url",
                            )
                        scene_provider = "image_fallback"
                        visual_fallback_reasons.append(fallback_reason)
                        log.info(
                            "scene_visual scene=%02d provider=image_fallback status=used reason=%s",
                            index,
                            fallback_reason[:600],
                        )
                    scene_error = "; ".join(item["reason"] for item in scene_errors) if scene_errors else None
                    scene_results.append({
                        "scene": index,
                        "source_scene": source_scene,
                        "provider": scene_provider or "image_fallback",
                        "error": scene_error,
                        "prompt_used": visual_prompt,
                    })
                    scene_video_providers.append({
                        "scene": index,
                        "provider": scene_provider or "image_fallback",
                    })
                    image_paths.append(image_path)
            if visual_fallback_reasons and on_agent:
                on_agent(
                    "scene_director",
                    "completed",
                    None,
                    "visual_fallback: " + "; ".join(visual_fallback_reasons)[:900],
                )

            captions_path = folder / "captions.srt"
            with _tracked_stage("caption_sync", on_step), _tracked_agent("caption_sync", on_agent):
                write_captions(script, captions_path, scene_duration)
            output_path = folder / "short.mp4"
            with _tracked_stage("ffmpeg", on_step), _tracked_agent(
                "brand_compositor",
                on_agent,
                include_error_detail=True,
            ):
                watermark_path = _configured_watermark_path()
                timeout_seconds = ffmpeg_timeout_seconds()
                command = build_ffmpeg_command(
                    image_paths,
                    audio_path,
                    captions_path,
                    output_path,
                    ffmpeg_bin=ffmpeg_bin,
                    scene_duration=scene_duration,
                    visual_style=visual_style,
                    format_length=format_length,
                    watermark_image_path=watermark_path,
                )
                try:
                    _run_ffmpeg(command, timeout_seconds, image_overlay=watermark_path is not None)
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as image_error:
                    if watermark_path is None:
                        raise MediaPipelineError(
                            f"ffmpeg failed ({_ffmpeg_failure_detail(image_error)}; image_overlay=inactive)",
                            stage="ffmpeg",
                        ) from image_error
                    log.warning(
                        "ffmpeg_image_overlay_retry event=start reason=%s fallback=drawtext",
                        _ffmpeg_failure_detail(image_error),
                    )
                    output_path.unlink(missing_ok=True)
                    if on_step:
                        on_step("ffmpeg_progress")
                    fallback_command = build_ffmpeg_command(
                        image_paths,
                        audio_path,
                        captions_path,
                        output_path,
                        ffmpeg_bin=ffmpeg_bin,
                        scene_duration=scene_duration,
                        visual_style=visual_style,
                        format_length=format_length,
                        watermark_opacity=_watermark_opacity(None),
                    )
                    try:
                        _run_ffmpeg(fallback_command, timeout_seconds, image_overlay=False)
                    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as fallback_error:
                        output_path.unlink(missing_ok=True)
                        raise MediaPipelineError(
                            "ffmpeg failed "
                            f"({_ffmpeg_failure_detail(fallback_error)}; "
                            "image_overlay=active; drawtext_fallback=failed)",
                            stage="ffmpeg",
                        ) from fallback_error
                    log.warning(
                        "ffmpeg_image_overlay_retry event=done image_overlay=active "
                        "fallback=drawtext"
                    )

            with _tracked_stage("upload", on_step):
                media_url = uploader.upload(output_path, script["title"], dry_run=dry_run)
                if not isinstance(media_url, str) or not media_url.startswith("https://"):
                    raise MediaPipelineError(
                        "Media upload provider must return a public HTTPS media_url",
                        stage="upload",
                    )
            output_width, output_height = output_video_dimensions(format_length)
            used_providers = {item["provider"] for item in scene_video_providers}
            return {
                "status": "rendered",
                "media_url": media_url,
                "reason": None,
                "dry_run": dry_run,
                "width": output_width,
                "height": output_height,
                "format_length": format_length,
                "animation_mode": animation_mode,
                "style_preset": visual_style,
                "style_anchor": visual_anchor,
                "duration_seconds": target_duration,
                "video_provider": (
                    next(iter(used_providers))
                    if len(used_providers) == 1
                    else "mixed"
                    if used_providers
                    else None
                ),
                "scene_video_providers": scene_video_providers,
                "scenes": scene_results,
                "provider_errors": provider_errors,
            }


def render_image_with_uploader(
    script: dict,
    uploader,
    *,
    visual_style: str = "real_cinematic",
    genre: str = "auto",
    format_length: str = "short",
    on_step: Callable[[str], None] | None = None,
    on_agent: Callable[[str, str, int | None, str | None], None] | None = None,
) -> dict:
    provider = image_visual_provider()
    if provider is None:
        raise MediaPipelineError(
            "Configure MEDIA_VISUAL_URL, PEXELS_API_KEY, or UNSPLASH_ACCESS_KEY for image posts",
            stage="image_generation",
        )
    upload_image = getattr(uploader, "upload_image", None)
    if not callable(upload_image):
        raise MediaPipelineError("The configured storage adapter does not support image uploads", stage="image_upload")

    scenes = script.get("scenes") if isinstance(script.get("scenes"), list) else []
    scene = scenes[0] if scenes and isinstance(scenes[0], dict) else {}
    source_prompt = scene.get("visual") or script.get("title") or script.get("caption") or "A useful short-form post"
    prompt = visual_style_prompt(
        str(source_prompt),
        visual_style,
        genre=genre,
        format_length=format_length,
        faceless=True,
    )
    with tempfile.TemporaryDirectory(prefix="shorts-image-") as workdir:
        folder = Path(workdir)
        source_path = folder / ("source.jpg" if provider in {"pexels", "unsplash"} else "source.png")
        with _tracked_stage("image_generation", on_step), _tracked_agent("scene_director", on_agent):
            if on_step:
                on_step("image_generation_progress")
            if provider == "pexels":
                _download_pexels_photo(prompt, source_path)
            elif provider == "unsplash":
                _download_unsplash_photo(prompt, source_path, on_heartbeat=(
                    (lambda: on_step("image_generation_progress")) if on_step else None
                ))
            else:
                _post_asset(
                    os.getenv("MEDIA_VISUAL_URL", "").strip(),
                    os.getenv("MEDIA_VISUAL_API_KEY", "").strip(),
                    {"prompt": prompt, "aspect_ratio": "4:5", "format": "png"},
                    source_path,
                    url_field="image_url",
                )

        output_path = folder / "branded-post.png"
        with _tracked_stage("image_composite", on_step), _tracked_agent("brand_compositor", on_agent):
            _composite_image_post(source_path, output_path, script, visual_style=visual_style)

        with _tracked_stage("image_upload", on_step):
            media_url = upload_image(output_path, script.get("title") or "Eaglebytes image post")
        if not isinstance(media_url, str) or not media_url.startswith("https://"):
            raise MediaPipelineError("Image upload provider must return a public HTTPS media URL", stage="image_upload")
        return {
            "status": "rendered_image",
            "media_url": media_url,
            "reason": None,
            "dry_run": False,
            "width": 1080,
            "height": 1350,
            "copy": script.get("caption", ""),
            "hashtags": list(script.get("hashtags") or []),
        }


def get_renderer() -> MediaRenderer:
    return ConfiguredMediaRenderer() if is_configured() else DryRunRenderer()


def render_script(script: dict) -> dict:
    """Use configured HTTP adapters or safely leave the generated script ready for media."""
    return get_renderer().render(script)
