"""Run: python test_main.py  (set TEST_DATABASE_URL to test against Postgres; its tables are dropped)."""
import os
import tempfile
import time

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
for key in (
    "GEMINI_API_KEY", "GROQ_API_KEY", "N8N_WEBHOOK_URL", "ACTIVEPIECES_WEBHOOK_URL",
    "ACTIVEPIECES_YOUTUBE_WEBHOOK_URL", "ACTIVEPIECES_INSTAGRAM_WEBHOOK_URL",
    "ACTIVEPIECES_FACEBOOK_WEBHOOK_URL", "ACTIVEPIECES_LINKEDIN_WEBHOOK_URL",
    "YOUTUBE_PUBLISH_WEBHOOK_URL", "INSTAGRAM_PUBLISH_WEBHOOK_URL",
    "FACEBOOK_PUBLISH_WEBHOOK_URL", "LINKEDIN_PUBLISH_WEBHOOK_URL", "YOUTUBE_API_KEY",
    "MEDIA_TTS_URL", "MEDIA_TTS_API_KEY", "MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY",
    "MEDIA_UPLOAD_URL", "MEDIA_UPLOAD_API_KEY", "VIDEO_GEN_URL", "VIDEO_GEN_API_KEY",
    "VIDEO_PROVIDER", "COVERR_API_KEY", "RUNWAYML_API_SECRET", "RUNWAY_FALLBACK",
    "DRY_RUN",
    "CLOUDINARY_URL", "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET",
    "TTS_PROVIDER", "TTS_EDGE_VOICE", "PEXELS_API_KEY", "UNSPLASH_ACCESS_KEY",
    "PRODUCTION_JOB_STALE_SECONDS",
    "FFMPEG_TIMEOUT_SECONDS",
    "VIDEO_WIDTH", "VIDEO_HEIGHT",
    "WATERMARK_TEXT", "WATERMARK_IMAGE_PATH", "WATERMARK_IMAGE_URL",
    "WATERMARK_POSITION", "WATERMARK_OPACITY",
    "TENANT_API_KEYS", "OAUTH_ENCRYPTION_KEY", "OAUTH_REDIRECT_BASE_URL", "FRONTEND_BASE_URL",
    "YOUTUBE_OAUTH_CLIENT_ID", "YOUTUBE_OAUTH_CLIENT_SECRET",
    "INSTAGRAM_OAUTH_CLIENT_ID", "INSTAGRAM_OAUTH_CLIENT_SECRET",
    "FACEBOOK_OAUTH_CLIENT_ID", "FACEBOOK_OAUTH_CLIENT_SECRET",
    "LINKEDIN_OAUTH_CLIENT_ID", "LINKEDIN_OAUTH_CLIENT_SECRET",
    "ENABLE_LI",
):
    os.environ[key] = ""
os.environ["PRODUCTION_JOB_STALE_SECONDS"] = "600"
os.environ["API_ACCESS_TOKEN"] = "t"
os.environ["TENANT_API_KEYS"] = ""
os.environ["ENABLE_IG"] = " TRUE "
os.environ["ENABLE_YT"] = " YeS "
os.environ["ENABLE_FB"] = " false "

import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, text

import agents
import db
import discovery
import main
import media_pipeline
import production_pipeline
import storage_pipeline
from text_normalization import normalize_text

try:
    production_pipeline._validate_public_mp4_url("https://cdn.example.test/not-a-video.mov")
    raise AssertionError("auto-production accepted a non-MP4 media URL")
except production_pipeline.ProductionError:
    pass

VOICEOVER = (
    "Start with the surprising result, then show how a small change makes it possible. "
    "Use a clear vertical shot and explain each step in plain language. Point out the common "
    "mistake that slows beginners down, then demonstrate the better approach with close-up "
    "B-roll. Keep captions short so viewers can follow without sound. Show the finished result, "
    "share one practical takeaway, and invite viewers to try it today. End on the same image "
    "and phrase as the opening, so the video loops naturally. Save this guide and share your "
    "result in the comments."
)
SCRIPT = {
    "title": "Simple Garden Trick",
    "hook": "Save 20% with this simple garden trick",
    "voiceover": VOICEOVER,
    "scenes": [{
        "visual": "Vertical 9:16 close-up B-roll of seedlings",
        "voiceover": VOICEOVER,
        "on_screen_caption": "Try this garden trick",
    }],
    "caption": "A simple garden tip",
    "description": "A practical gardening tip.",
    "hashtags": ["#gardening", "#plants", "#beginner"],
    "pinned_comment": "What will you grow?",
}
AUTH = {"Authorization": "Bearer t"}
db.Base.metadata.drop_all(db.engine)

legacy_engine = create_engine("sqlite:///:memory:")
with legacy_engine.begin() as connection:
    connection.execute(text(
        "CREATE TABLE production_jobs (id INTEGER PRIMARY KEY, status VARCHAR(32), updated_at DATETIME)"
    ))
    connection.execute(text(
        "INSERT INTO production_jobs (id, status, updated_at) VALUES (1, 'rendering', '2026-12-25 10:00:00')"
    ))
db.ensure_production_job_stage_columns(legacy_engine)
legacy_columns = {column["name"] for column in inspect(legacy_engine).get_columns("production_jobs")}
assert {
    "current_stage", "stage_updated_at", "language", "views", "likes", "shares",
    "comments", "estimated_earnings_usd", "animation_mode", "style_anchor",
} <= legacy_columns
with legacy_engine.connect() as connection:
    migrated_job = connection.execute(text(
        "SELECT current_stage, stage_updated_at, language, views, likes, shares, comments, "
        "estimated_earnings_usd, animation_mode, style_anchor FROM production_jobs WHERE id = 1"
    )).one()
    assert migrated_job.current_stage == "tts" and migrated_job.stage_updated_at is not None
    assert migrated_job.language == "en-US"
    assert (migrated_job.views, migrated_job.likes, migrated_job.shares, migrated_job.comments) == (0, 0, 0, 0)
    assert migrated_job.estimated_earnings_usd == 0
    assert migrated_job.animation_mode == "auto" and migrated_job.style_anchor == ""
legacy_engine.dispose()

ranked = discovery.rank_video_details([
    {
        "id": "fast",
        "snippet": {
            "title": "Fast example",
            "channelTitle": "Channel",
            "publishedAt": "2026-03-10T07:00:00Z",
        },
        "statistics": {"viewCount": "1000", "likeCount": "100", "commentCount": "10"},
        "contentDetails": {"duration": "PT59S"},
    },
    {
        "id": "too-long",
        "snippet": {"publishedAt": "2026-03-10T07:00:00Z"},
        "statistics": {"viewCount": "999999"},
        "contentDetails": {"duration": "PT61S"},
    },
    {
        "id": "too-old",
        "snippet": {"publishedAt": "2026-03-01T07:00:00Z"},
        "statistics": {"viewCount": "999999"},
        "contentDetails": {"duration": "PT20S"},
    },
], topic="gardening", now=datetime(2026, 3, 10, 12, tzinfo=timezone.utc))
assert len(ranked) == 1 and ranked[0]["video_id"] == "fast"
assert ranked[0]["velocity_score"] == 222
assert ranked[0]["url"] == "https://www.youtube.com/shorts/fast"

real_discover = discovery.discover_youtube_shorts
real_call_llm = agents.call_llm
assert agents.video_discovery_context("gardening")["source"] == "unavailable"
discovery.discover_youtube_shorts = lambda topic: (_ for _ in ()).throw(
    discovery.DiscoveryError("YouTube quota reached")
)
os.environ["GEMINI_API_KEY"] = ""
assert agents.video_discovery_context("gardening")["source"] == "unavailable"
os.environ["GEMINI_API_KEY"] = "test-key"
grounding_calls = []
agents.call_llm = lambda prompt, **kwargs: (
    grounding_calls.append(kwargs)
    or {
        "text": "Fast hook, quick demonstration, close-up visual.",
        "sources": [{"title": "Example Short", "uri": "https://www.youtube.com/shorts/abc123"}],
    }
)
grounded_context = agents.video_discovery_context("gardening")
assert grounded_context["source"] == "gemini_grounding"
assert grounded_context["videos"][0]["video_id"] == "abc123"
assert grounding_calls == [{"web_search": True}]
agents.call_llm = real_call_llm

real_http_post = agents.httpx.post
real_sleep = agents.time.sleep
os.environ["GEMINI_API_KEY"] = "mock-gemini-key"
os.environ["GROQ_API_KEY"] = "mock-groq-key"
gemini_http_calls = []
backoff_calls = []


def bounded_llm_post(url, **kwargs):
    request = httpx.Request("POST", url)
    if "generativelanguage.googleapis.com" in url:
        gemini_http_calls.append(url)
        code = 429 if len(gemini_http_calls) == 1 else 503
        return httpx.Response(code, request=request)
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": "Groq fallback succeeded"}}]},
        request=request,
    )


agents.httpx.post = bounded_llm_post
agents.time.sleep = lambda seconds: backoff_calls.append(seconds)
try:
    bounded_result = agents.call_llm(
        "bounded retry test",
        gemini_max_attempts=2,
    )
    assert bounded_result["provider"] == "groq"
    assert len(gemini_http_calls) == 2 and len(set(gemini_http_calls)) == 2
    assert backoff_calls == [0.5]
finally:
    agents.httpx.post = real_http_post
    agents.time.sleep = real_sleep
    os.environ["GEMINI_API_KEY"] = ""
    os.environ["GROQ_API_KEY"] = ""

discovery.discover_youtube_shorts = real_discover
agents.call_llm = real_call_llm

dry_media = media_pipeline.get_renderer().render({"scenes": [{}]})
assert dry_media["status"] == "ready_for_media" and dry_media["media_url"] is None
assert dry_media["dry_run"] is True
dry_run_script_provider = production_pipeline.MockScriptProvider()
polished_script = dry_run_script_provider.create_script(
    "beginner home gardening in three useful steps",
    "Instagram Reels",
    {},
)
assert polished_script["title"] == "Beginner Home Gardening Guide"
assert "title_truncated" in polished_script["normalization_warnings"]
long_topic_script = dry_run_script_provider.create_script(
    " ".join(["gardening"] * 40),
    "Instagram Reels",
    {},
)
assert "voiceover_truncated" in long_topic_script["normalization_warnings"]
assert " ".join(scene["voiceover"] for scene in long_topic_script["scenes"]) == long_topic_script["voiceover"]
real_video_discovery_context = agents.video_discovery_context
research_prompts = []
research_json = {
    "trend_scout": {
        "trending_angles": [
            {"topic": "Small-space herb gardens", "angle": "Show a compact planting setup."},
            {"topic": "Watering seedlings", "angle": "Compare a common mistake with a better method."},
            {"topic": "Harvesting basil", "angle": "Reveal how to encourage regrowth."},
        ],
    },
    "competitor_analyzer": {
        "winning_hook_patterns": ["Lead with a visible result"],
        "avoid_cliches": ["This one trick"],
    },
    "topic_ranker": {
        "selected_topic": "Harvest basil for regrowth",
        "angle_summary": "Show where to cut basil to encourage another harvest.",
    },
}
agents.call_llm = lambda prompt, **kwargs: (
    research_prompts.append(prompt) or {"text": json.dumps(research_json)}
)
agents.video_discovery_context = lambda *args, **kwargs: {"source": "mock", "videos": []}
try:
    researched = production_pipeline.LiveResearchProvider().research(
        "home gardening",
        "YouTube Shorts",
        genre="documentary",
        visual_style="motion_graphic",
        format_length="episode",
    )
finally:
    agents.call_llm = real_call_llm
    agents.video_discovery_context = real_video_discovery_context
assert len(researched["trending_angles"]) == 3
assert researched["competitor_analysis"]["avoid_cliches"] == ["This one trick"]
assert researched["selected_topic"] == "Harvest basil for regrowth"
assert all(role in research_prompts[0] for role in ("trend_scout", "competitor_analyzer", "topic_ranker"))
assert "Genre: documentary" in research_prompts[0]
assert "Visual style: motion_graphic" in research_prompts[0]
assert "Format length: episode (3-8 minutes" in research_prompts[0]

real_content_script = agents.content_script
script_handoff_inputs = []
research_handoff = {
    "trend_scout": researched["trending_angles"],
    "competitor_analyzer": researched["competitor_analysis"],
    "topic_ranker": {
        "selected_topic": researched["selected_topic"],
        "angle_summary": researched["angle_summary"],
    },
}


def capture_script_handoff(topic, platform, **kwargs):
    script_handoff_inputs.append(kwargs["video_context"]["grounded_summary"])
    return {"script": SCRIPT}


agents.content_script = capture_script_handoff
try:
    production_pipeline.LiveScriptProvider().create_script(
        researched["selected_topic"],
        "YouTube Shorts",
        {
            **researched,
            "original_brief": "Home gardening",
            "language": "en-US",
            "genre": "documentary",
            "visual_style": "motion_graphic",
            "format_length": "short",
        },
    )
finally:
    agents.content_script = real_content_script
assert json.dumps(research_handoff, ensure_ascii=False) in script_handoff_inputs[0]

script_prompts = []
agents.call_llm = lambda prompt, **kwargs: (
    script_prompts.append(prompt) or {"text": json.dumps({
        **SCRIPT,
        "voiceover": " ".join(["narration"] * 500),
    })}
)
try:
    long_form_script = agents.content_script(
        "a small urban garden",
        "LinkedIn",
        video_context={"videos": [], "grounded_summary": "Grounded notes"},
        genre="documentary",
        visual_style="motion_graphic",
        format_length="episode",
        world_consistency="The setting remains a balcony garden.",
    )["script"]
finally:
    agents.call_llm = real_call_llm
assert "documentary" in script_prompts[0] and "motion_graphic" in script_prompts[0]
assert "episode, 3-8 minutes, landscape 16:9" in script_prompts[0]
assert "450-1000 words" in script_prompts[0]
assert "The setting remains a balcony garden." in script_prompts[0]
assert len(long_form_script["voiceover"].split()) == 500
assert long_form_script["scenes"][0]["aspect_ratio"] == "16:9"
assert "Landscape 16:9" in long_form_script["scenes"][0]["visual"]

scripting_responses = iter([
    "```json\n{malformed response}\n```",
    json.dumps(SCRIPT),
])
scripting_retry_calls = []
scripting_backoffs = []
real_sleep = agents.time.sleep
class ScriptingRetryUploader:
    def upload(self, file_path, title, *, dry_run=False):
        assert dry_run is True
        return "https://cdn.example.test/scripting-retry.mp4"


agents.call_llm = lambda prompt, **kwargs: (
    scripting_retry_calls.append(prompt) or {"text": next(scripting_responses)}
)
agents.time.sleep = scripting_backoffs.append
agents.video_discovery_context = lambda *args, **kwargs: {"source": "mock", "videos": []}
try:
    scripting_recovery = production_pipeline.run_production(
        "urban gardening for beginners",
        "YouTube Shorts",
        dry_run=True,
        research_provider=production_pipeline.MockResearchProvider(),
        script_provider=production_pipeline.LiveScriptProvider(),
        media_producer=production_pipeline.DryRunMediaProducer(),
        uploader=ScriptingRetryUploader(),
    )
finally:
    agents.call_llm = real_call_llm
    agents.time.sleep = real_sleep
    agents.video_discovery_context = real_video_discovery_context
recovered_architect = {
    entry["agent_id"]: entry for entry in scripting_recovery["agent_trace"]
}["script_architect"]
assert len(scripting_retry_calls) == 2
assert scripting_backoffs == [0.5]
assert recovered_architect["status"] == "completed"
assert "Recovered from scripting LLM error" in recovered_architect["detail"]
assert scripting_recovery["scripting_diagnostics"][0]["status_code"] == 502
assert scripting_recovery["script"]["title"] == SCRIPT["title"]
redacted_scripting_error = agents.scripting_error_details(
    RuntimeError("upstream HTTP 503 token=do-not-log")
)
assert redacted_scripting_error["status_code"] == 503
assert "do-not-log" not in redacted_scripting_error["snippet"]

scripting_fallback_backoffs = []
agents.call_llm = lambda *args, **kwargs: {"text": "```json\n{malformed}\n```"}
agents.time.sleep = scripting_fallback_backoffs.append
try:
    scripting_fallback = agents.content_script(
        "long cinematic brief about an urban garden",
        "YouTube Shorts",
        video_context={"videos": [], "grounded_summary": ""},
    )
finally:
    agents.call_llm = real_call_llm
    agents.time.sleep = real_sleep
assert scripting_fallback["provider"] == "deterministic_fallback"
assert len(scripting_fallback_backoffs) == 2
assert len(scripting_fallback["script"]["voiceover"].split()) >= 80

assert media_pipeline.visual_style_prompt(
    "a mysterious old observatory",
    "3d_animated",
    genre="history_mystery",
    format_length="film",
).find("16:9") >= 0
assert set(media_pipeline.style_presets["anime"]) >= {
    "art_direction", "camera_motion", "lighting", "negative_terms",
}
assert media_pipeline.resolve_animation_mode("auto", "anime", "cinematic_story") == "generative"
assert media_pipeline.resolve_animation_mode("auto", "real_cinematic", "auto") == "stock"
assert media_pipeline.resolve_animation_mode("auto", "documentary", "documentary") == "stock"
assert media_pipeline.resolve_animation_mode("stock", "anime", "cinematic_story") == "stock"
assert "Shared visual anchor" in media_pipeline.visual_continuity_anchor(
    "ocean exploration", "sci_fi", "documentary",
)
assert 30 <= media_pipeline.target_duration_seconds("short", 80) <= 60
assert 180 <= media_pipeline.target_duration_seconds("episode", 450) <= 480
assert 600 <= media_pipeline.target_duration_seconds("film", 1300) <= 1500
assert media_pipeline.target_duration_seconds("film", 50_000) == 1500
os.environ["WATERMARK_TEXT"] = "Activepieces FFmpeg Multi-Agent"
os.environ["WATERMARK_IMAGE_PATH"] = "assets/activepieces-logo.png"
os.environ["WATERMARK_IMAGE_URL"] = "https://example.invalid/automation-logo.png"
assert media_pipeline._configured_watermark_path() == media_pipeline.WATERMARK_DEFAULT_PATH
ffmpeg_command = media_pipeline.build_ffmpeg_command(
    [Path("scene.png")],
    Path("voice.wav"),
    Path("captions.srt"),
    Path("short.mp4"),
)
assert "720:1280" in " ".join(ffmpeg_command)
assert "subtitles=" in " ".join(ffmpeg_command)
assert "-preset" in ffmpeg_command and ffmpeg_command[ffmpeg_command.index("-preset") + 1] == "ultrafast"
assert ffmpeg_command[ffmpeg_command.index("-crf") + 1] == "27"
assert "-tune" in ffmpeg_command and ffmpeg_command[ffmpeg_command.index("-tune") + 1] == "fastdecode"
assert "-threads" in ffmpeg_command and ffmpeg_command[ffmpeg_command.index("-threads") + 1] == "1"
assert "-b:v" not in ffmpeg_command
assert ffmpeg_command[ffmpeg_command.index("-maxrate") + 1] == "2500k"
assert ffmpeg_command[ffmpeg_command.index("-bufsize") + 1] == "5000k"
assert ffmpeg_command[ffmpeg_command.index("-r") + 1] == "24"
assert "-pix_fmt" in ffmpeg_command and ffmpeg_command[ffmpeg_command.index("-pix_fmt") + 1] == "yuv420p"
assert "-movflags" in ffmpeg_command and ffmpeg_command[ffmpeg_command.index("-movflags") + 1] == "+faststart"
assert "-s" not in ffmpeg_command
assert media_pipeline.output_video_dimensions("short") == (720, 1280)
assert media_pipeline.output_video_dimensions("episode") == (1920, 1080)
os.environ["VIDEO_WIDTH"] = "540"
os.environ["VIDEO_HEIGHT"] = "960"
assert media_pipeline.output_video_dimensions("short") == (540, 960)
configured_resolution_command = media_pipeline.build_ffmpeg_command(
    [Path("scene.png")],
    Path("voice.wav"),
    Path("captions.srt"),
    Path("configured-short.mp4"),
)
assert "scale=540:960" in " ".join(configured_resolution_command)
os.environ["VIDEO_HEIGHT"] = ""
try:
    media_pipeline.output_video_dimensions("short")
    raise AssertionError("Short video dimensions accepted a missing VIDEO_HEIGHT")
except media_pipeline.MediaPipelineError as exc:
    assert "VIDEO_WIDTH and VIDEO_HEIGHT" in str(exc)
os.environ["VIDEO_WIDTH"] = "640"
os.environ["VIDEO_HEIGHT"] = "1280"
try:
    media_pipeline.output_video_dimensions("short")
    raise AssertionError("Short video dimensions accepted a non-9:16 aspect ratio")
except media_pipeline.MediaPipelineError as exc:
    assert "9:16" in str(exc)
os.environ["VIDEO_WIDTH"] = ""
os.environ["VIDEO_HEIGHT"] = ""
fallback_filter = ffmpeg_command[ffmpeg_command.index("-filter_complex") + 1]
long_form_command = media_pipeline.build_ffmpeg_command(
    [Path("scene-1.png"), Path("scene-2.mp4")],
    Path("voice.wav"),
    Path("long-captions.srt"),
    Path("episode.mp4"),
    visual_style="motion_graphic",
    format_length="episode",
    watermark_image_path=media_pipeline.WATERMARK_DEFAULT_PATH,
)
long_form_filter = long_form_command[long_form_command.index("-filter_complex") + 1]
assert "scale=1920:1080" in long_form_filter and "s=1920x1080:fps=24" in long_form_filter
assert long_form_command[long_form_command.index("-r") + 1] == "24"
assert "eq=contrast=1.12:saturation=1.12" in long_form_filter
assert long_form_filter.count("overlay=") == 1 and long_form_filter.count("drawtext=") == 0
assert fallback_filter.count("drawtext=") == 1
assert fallback_filter.count("overlay=") == 0
fallback_drawtext = fallback_filter.split("drawtext=", 1)[1]
assert fallback_drawtext.startswith("text='Eaglebytes'")
assert all(name not in fallback_drawtext for name in ("Activepieces", "FFmpeg", "Multi-Agent"))
assert media_pipeline._configured_watermark_path() == media_pipeline.WATERMARK_DEFAULT_PATH
image_watermark_command = media_pipeline.build_ffmpeg_command(
    [Path("scene.png")],
    Path("voice.wav"),
    Path("captions.srt"),
    Path("short.mp4"),
    watermark_image_path=media_pipeline.WATERMARK_DEFAULT_PATH,
    watermark_position="bottom-left",
    watermark_opacity=0.65,
)
image_watermark_filter = image_watermark_command[image_watermark_command.index("-filter_complex") + 1]
assert "overlay=x=W-w-48:y=48" in image_watermark_filter
assert image_watermark_filter.count("overlay=") == 1
assert image_watermark_filter.count("drawtext=") == 0
assert "scale=220:-1:flags=fast_bilinear,format=rgba,colorchannelmixer=aa=0.65" in image_watermark_filter
framerates = [
    image_watermark_command[index + 1]
    for index, value in enumerate(image_watermark_command[:-1])
    if value == "-framerate"
]
assert framerates == ["1", "1"]
assert image_watermark_command[image_watermark_command.index("-threads") + 1] == "1"
assert image_watermark_command[image_watermark_command.index("-pix_fmt") + 1] == "yuv420p"
assert image_watermark_command[image_watermark_command.index("-movflags") + 1] == "+faststart"
assert str(media_pipeline.WATERMARK_DEFAULT_PATH) in image_watermark_command
assert "zoompan=" in image_watermark_filter
assert "d=144:s=720x1280:fps=24" in image_watermark_filter
assert "eq=contrast=1.04:saturation=1.08" in image_watermark_filter
assert "MarginV=520" in image_watermark_filter and "Shadow=2" in image_watermark_filter
logo_filter = image_watermark_filter.split(";")[-1].split("[watermark]", 1)[0]
assert all(name not in logo_filter for name in ("Activepieces", "FFmpeg", "Multi-Agent"))
animated_command = media_pipeline.build_ffmpeg_command(
    [Path("scene-1.png"), Path("scene-2.png"), Path("scene-3.png")],
    Path("voice.wav"),
    Path("captions.srt"),
    Path("animated.mp4"),
    scene_duration=4,
)
animated_filter = animated_command[animated_command.index("-filter_complex") + 1]
assert animated_filter.count("zoompan=") == 3
assert animated_filter.count("xfade=transition=fade:duration=0.35:") == 1
assert animated_filter.count("xfade=transition=smoothleft:duration=0.35:") == 1
assert "z='min(1+0.08,1+0.08*on/102)'" in animated_filter
assert "z='max(1,1+0.08-0.08*on/102)'" in animated_filter
assert "offset=3.883333" in animated_filter and "offset=7.766667" in animated_filter
with tempfile.TemporaryDirectory() as caption_dir:
    captions_path = Path(caption_dir) / "captions.srt"
    media_pipeline.write_captions(
        {
            "scenes": [
                {"on_screen_caption": "one two three four five"},
                {"on_screen_caption": "alpha beta gamma delta epsilon zeta eta"},
            ],
        },
        captions_path,
        scene_duration=4,
    )
    caption_blocks = captions_path.read_text(encoding="utf-8").strip().split("\n\n")
    caption_lines = [block.splitlines()[2] for block in caption_blocks]
    assert caption_lines == [
        "one two three",
        "four five",
        "alpha beta gamma",
        "delta epsilon zeta eta",
    ]
    assert all(2 <= len(line.split()) <= 4 for line in caption_lines)
    assert caption_blocks[0].splitlines()[1].startswith("00:00:00,000 --> ")
non_brand_image_command = media_pipeline.build_ffmpeg_command(
    [Path("scene.png")],
    Path("voice.wav"),
    Path("captions.srt"),
    Path("short.mp4"),
    watermark_image_path=Path("activepieces-logo.png"),
)
non_brand_filter = non_brand_image_command[non_brand_image_command.index("-filter_complex") + 1]
assert "drawtext=text='Eaglebytes'" in non_brand_filter
assert "activepieces-logo.png" not in non_brand_image_command
assert media_pipeline.ffmpeg_timeout_seconds() == 300
os.environ["FFMPEG_TIMEOUT_SECONDS"] = "417"
assert media_pipeline.ffmpeg_timeout_seconds() == 417
os.environ["FFMPEG_TIMEOUT_SECONDS"] = "600"
try:
    media_pipeline.ffmpeg_timeout_seconds()
    raise AssertionError("FFmpeg timeout accepted a value reaching the stale-job deadline")
except media_pipeline.MediaPipelineError as exc:
    assert "PRODUCTION_JOB_STALE_SECONDS" in str(exc)
os.environ["FFMPEG_TIMEOUT_SECONDS"] = "not-a-number"
try:
    media_pipeline.ffmpeg_timeout_seconds()
    raise AssertionError("FFmpeg timeout accepted a non-integer")
except media_pipeline.MediaPipelineError as exc:
    assert "FFMPEG_TIMEOUT_SECONDS" in str(exc)
os.environ["FFMPEG_TIMEOUT_SECONDS"] = ""
assert media_pipeline._configured_watermark_path() == media_pipeline.WATERMARK_DEFAULT_PATH
assert media_pipeline.edge_voice_for_language("en-US") == "en-US-AriaNeural"
assert media_pipeline.edge_voice_for_language("hi-IN") == "hi-IN-SwaraNeural"
assert media_pipeline.edge_voice_for_language("bn-IN") == "bn-IN-TanishaaNeural"
assert media_pipeline.edge_voice_for_language("es-ES") == "es-ES-ElviraNeural"
assert media_pipeline.edge_voice_for_language("fr-FR") == "fr-FR-DeniseNeural"
assert media_pipeline.edge_voice_for_language("pt-BR") == "pt-BR-FranciscaNeural"
assert media_pipeline.default_language() == "en-US"
assert media_pipeline.edge_voice_for_language("hi-IN") == "hi-IN-SwaraNeural"
os.environ["TTS_EDGE_VOICE"] = "hi-IN-CustomNeural"
assert media_pipeline.default_language() == "hi-IN"
assert media_pipeline.edge_voice_for_language("hi-IN") == "hi-IN-CustomNeural"
assert media_pipeline.edge_voice_for_language("en-US") == "en-US-AriaNeural"
os.environ["TTS_EDGE_VOICE"] = ""
try:
    media_pipeline.build_ffmpeg_command(
        [Path("scene.png")], Path("voice.wav"), Path("captions.srt"), Path("short.mp4"),
        watermark_opacity=1.1,
    )
    raise AssertionError("FFmpeg builder accepted invalid watermark opacity")
except media_pipeline.MediaPipelineError:
    pass
assert normalize_text("FranÃ§ais") == "Français"
assert normalize_text("âthey") == "they"
assert normalize_text("â»ï¸ð±") == ""
assert "âthey" not in normalize_text("A âthey should appear")

os.environ["TTS_PROVIDER"] = "edge"
assert media_pipeline.tts_provider() == "edge"
os.environ["MEDIA_TTS_URL"] = "https://tts.example.test/speech"
os.environ["MEDIA_TTS_API_KEY"] = "mock-tts-key"
assert media_pipeline.tts_provider() == "http"
os.environ["MEDIA_TTS_URL"] = ""
os.environ["MEDIA_TTS_API_KEY"] = ""
os.environ["TTS_PROVIDER"] = ""
os.environ["PEXELS_API_KEY"] = "mock-pexels-key"
assert media_pipeline.visual_provider() == "pexels"
os.environ["UNSPLASH_ACCESS_KEY"] = "mock-unsplash-key"
assert media_pipeline.visual_provider() == "pexels"
os.environ["PEXELS_API_KEY"] = ""
assert media_pipeline.visual_provider() == "unsplash"
os.environ["MEDIA_VISUAL_URL"] = "https://visual.example.test/image"
os.environ["MEDIA_VISUAL_API_KEY"] = "mock-visual-key"
assert media_pipeline.visual_provider() == "http"
os.environ["VIDEO_GEN_URL"] = "https://video.example.test/generate"
os.environ["VIDEO_GEN_API_KEY"] = "mock-video-key"
assert media_pipeline.visual_provider() == "video_gen"
os.environ["COVERR_API_KEY"] = "mock-coverr-key"
os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
os.environ["VIDEO_PROVIDER"] = "auto"
assert media_pipeline.configured_video_provider() == "coverr"
assert media_pipeline.visual_provider() == "coverr"
os.environ["COVERR_API_KEY"] = ""
assert media_pipeline.configured_video_provider() == "runway"
assert media_pipeline.runway_fallback_enabled() is True
os.environ["RUNWAY_FALLBACK"] = "true"
os.environ["VIDEO_PROVIDER"] = "runway"
os.environ["RUNWAY_FALLBACK"] = ""
assert media_pipeline.configured_video_provider() == "runway"
os.environ["VIDEO_PROVIDER"] = "unsupported"
try:
    media_pipeline.configured_video_provider()
    raise AssertionError("Invalid VIDEO_PROVIDER was accepted")
except media_pipeline.MediaPipelineError as exc:
    assert "VIDEO_PROVIDER" in str(exc)
for key in (
    "MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY", "VIDEO_GEN_URL", "VIDEO_GEN_API_KEY",
    "UNSPLASH_ACCESS_KEY", "VIDEO_PROVIDER", "COVERR_API_KEY",
    "RUNWAYML_API_SECRET", "RUNWAY_FALLBACK",
):
    os.environ[key] = ""
os.environ["PEXELS_API_KEY"] = "mock-pexels-key"


@contextmanager
def mock_stream_response(response):
    yield response


real_httpx_get = httpx.get
real_httpx_stream = httpx.stream
pexels_calls = []


def mock_pexels_get(url, **kwargs):
    pexels_calls.append((url, kwargs))
    return httpx.Response(200, json={
        "photos": [{
            "width": 1200,
            "height": 1800,
            "src": {"portrait": "https://images.pexels.invalid/portrait.jpg"},
        }],
    }, request=httpx.Request("GET", url))


def mock_pexels_stream(method, url, **kwargs):
    return mock_stream_response(httpx.Response(
        200,
        content=b"mock-jpeg",
        request=httpx.Request(method, url),
    ))


httpx.get = mock_pexels_get
httpx.stream = mock_pexels_stream
try:
    with tempfile.TemporaryDirectory() as workdir:
        photo_path = Path(workdir) / "scene.jpg"
        media_pipeline._download_pexels_photo("Vertical 9:16 garden planting scene", photo_path)
        assert photo_path.read_bytes() == b"mock-jpeg"
    assert pexels_calls[0][1]["headers"]["Authorization"] == "mock-pexels-key"
    assert pexels_calls[0][1]["params"]["orientation"] == "portrait"
finally:
    httpx.get = real_httpx_get
    httpx.stream = real_httpx_stream

coverr_calls = []
real_httpx_get = httpx.get
real_httpx_stream = httpx.stream


def mock_coverr_get(url, **kwargs):
    coverr_calls.append((url, kwargs))
    if "filter" in kwargs["params"]:
        return httpx.Response(200, json={"hits": []}, request=httpx.Request("GET", url))
    return httpx.Response(
        200,
        json={"hits": [{
            "title": "Antarctica snow radar station",
            "tags": ["antarctica", "snow", "radar"],
            "urls": {"mp4_preview": "https://cdn.coverr.invalid/clip.mp4"},
        }]},
        request=httpx.Request("GET", url),
    )


httpx.get = mock_coverr_get
httpx.stream = mock_pexels_stream
os.environ["COVERR_API_KEY"] = "mock-coverr-key"
try:
    with tempfile.TemporaryDirectory() as workdir:
        video_path = Path(workdir) / "coverr-scene.mp4"
        downloaded, provider_errors = media_pipeline._download_coverr_video(
            "Antarctica snow radar cinematic scene", video_path
        )
        assert downloaded is True
        assert video_path.read_bytes() == b"mock-jpeg"
    assert provider_errors == ["HTTP 200: vertical search returned no video clips"]
    assert len(coverr_calls) == 2
    assert coverr_calls[0][0] == media_pipeline.COVERR_API_URL
    assert coverr_calls[0][1]["headers"]["x-api-key"] == "mock-coverr-key"
    assert coverr_calls[0][1]["params"] == {
        "query": "antarctica snow radar",
        "urls": "true",
        "page_size": 5,
        "filter": "is_vertical:true",
    }
    assert "filter" not in coverr_calls[1][1]["params"]
    mismatched_url, mismatch_reason = media_pipeline._coverr_video_url(
        {"hits": [{
            "title": "City traffic at sunset",
            "urls": {"mp4": "https://cdn.coverr.invalid/off-topic.mp4"},
        }]},
        {"antarctica", "snow", "radar"},
    )
    assert mismatched_url is None
    assert "no clips matching topic keywords" in mismatch_reason
finally:
    httpx.get = real_httpx_get
    httpx.stream = real_httpx_stream
    os.environ["COVERR_API_KEY"] = ""

real_httpx_get = httpx.get
os.environ["COVERR_API_KEY"] = "mock-coverr-key"
httpx.get = lambda url, **kwargs: httpx.Response(
    429,
    json={"error": "quota exceeded"},
    request=httpx.Request("GET", url),
)
try:
    with tempfile.TemporaryDirectory() as workdir:
        video_path = Path(workdir) / "coverr-rate-limited.mp4"
        downloaded, provider_errors = media_pipeline._download_coverr_video(
            "Antarctica snow radar", video_path
        )
    assert downloaded is False
    assert provider_errors and "HTTP 429" in provider_errors[0]
finally:
    httpx.get = real_httpx_get
    os.environ["COVERR_API_KEY"] = ""

real_httpx_post = httpx.post
real_httpx_get = httpx.get
real_download = media_pipeline._download
real_sleep = time.sleep
runway_posts = []
runway_polls = []


def mock_runway_post(url, **kwargs):
    runway_posts.append((url, kwargs))
    return httpx.Response(
        200,
        json={"id": "task-123"},
        request=httpx.Request("POST", url),
    )


def mock_runway_get(url, **kwargs):
    runway_polls.append((url, kwargs))
    result = {"status": "RUNNING"}
    if len(runway_polls) > 1:
        result = {"status": "SUCCEEDED", "output": ["https://cdn.runway.invalid/scene.mp4"]}
    return httpx.Response(200, json=result, request=httpx.Request("GET", url))


def mock_video_download(url, destination):
    assert url == "https://cdn.runway.invalid/scene.mp4"
    Path(destination).write_bytes(b"mock-runway-video")


httpx.post = mock_runway_post
httpx.get = mock_runway_get
media_pipeline._download = mock_video_download
time.sleep = lambda _seconds: None
os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
try:
    with tempfile.TemporaryDirectory() as workdir:
        runway_path = Path(workdir) / "runway-scene.mp4"
        downloaded, provider_error = media_pipeline._download_runway_video(
            "A moving cinematic snowstorm", runway_path
        )
        assert downloaded is True and provider_error is None
        assert runway_path.read_bytes() == b"mock-runway-video"
    request_url, request_options = runway_posts[0]
    assert request_url == f"{media_pipeline.RUNWAY_API_URL}/text_to_video"
    assert request_options["headers"]["Authorization"] == "Bearer mock-runway-key"
    assert request_options["headers"]["X-Runway-Version"] == "2024-11-06"
    assert request_options["json"]["ratio"] == "720:1280"
    assert request_options["json"]["duration"] == 5
    assert len(runway_polls) == 2
    assert all(url == f"{media_pipeline.RUNWAY_API_URL}/tasks/task-123" for url, _ in runway_polls)
finally:
    httpx.post = real_httpx_post
    httpx.get = real_httpx_get
    media_pipeline._download = real_download
    time.sleep = real_sleep
    os.environ["RUNWAYML_API_SECRET"] = ""

real_httpx_post = httpx.post
os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
httpx.post = lambda url, **kwargs: httpx.Response(
    503,
    json={"error": "temporarily unavailable"},
    request=httpx.Request("POST", url),
)
try:
    with tempfile.TemporaryDirectory() as workdir:
        runway_path = Path(workdir) / "runway-failure.mp4"
        downloaded, provider_error = media_pipeline._download_runway_video(
            "A moving cinematic snowstorm", runway_path
        )
    assert downloaded is False
    assert provider_error and "HTTP 503" in provider_error
finally:
    httpx.post = real_httpx_post
    os.environ["RUNWAYML_API_SECRET"] = ""

real_httpx_get = httpx.get
unsplash_calls = []
unsplash_stream_calls = []


def mock_unsplash_get(url, **kwargs):
    unsplash_calls.append((url, kwargs))
    if url == media_pipeline.UNSPLASH_API_URL:
        return httpx.Response(200, json={
            "results": [{
                "id": "portrait-photo",
                "width": 1200,
                "height": 1800,
                "urls": {"regular": "https://images.unsplash.invalid/photo.jpg"},
                "links": {"download_location": "https://api.unsplash.com/photos/portrait-photo/download"},
            }],
        }, request=httpx.Request("GET", url))
    if url == "https://api.unsplash.com/photos/portrait-photo/download":
        return httpx.Response(200, json={}, request=httpx.Request("GET", url))
    raise AssertionError(f"Unexpected Unsplash API request: {url}")


def mock_unsplash_stream(method, url, **kwargs):
    unsplash_stream_calls.append((method, url, kwargs))
    return mock_stream_response(httpx.Response(
        200,
        content=b"mock-unsplash-jpeg",
        request=httpx.Request(method, url),
    ))


httpx.get = mock_unsplash_get
httpx.stream = mock_unsplash_stream
os.environ["UNSPLASH_ACCESS_KEY"] = "mock-unsplash-key"
try:
    with tempfile.TemporaryDirectory() as workdir:
        photo_path = Path(workdir) / "unsplash-scene.jpg"
        unsplash_heartbeats = []
        media_pipeline._download_unsplash_photo(
            "Vertical 9:16 garden planting scene",
            photo_path,
            on_heartbeat=lambda: unsplash_heartbeats.append(True),
        )
        assert photo_path.read_bytes() == b"mock-unsplash-jpeg"
    search_url, search_kwargs = unsplash_calls[0]
    assert search_url == media_pipeline.UNSPLASH_API_URL
    assert search_kwargs["headers"]["Authorization"] == "Client-ID mock-unsplash-key"
    assert search_kwargs["params"]["orientation"] == "portrait"
    assert search_kwargs["timeout"] == media_pipeline.MEDIA_TIMEOUT
    assert unsplash_calls[1][0] == "https://api.unsplash.com/photos/portrait-photo/download"
    assert unsplash_stream_calls[0][1] == "https://images.unsplash.invalid/photo.jpg"
    assert len(unsplash_heartbeats) == 6
finally:
    httpx.get = real_httpx_get
    httpx.stream = real_httpx_stream
    os.environ["UNSPLASH_ACCESS_KEY"] = ""

real_httpx_get = httpx.get
real_httpx_stream = httpx.stream
unsplash_fallback_searches = []


def mock_unsplash_with_landscape_fallback(url, **kwargs):
    if url == media_pipeline.UNSPLASH_API_URL:
        params = kwargs["params"]
        unsplash_fallback_searches.append(dict(params))
        results = [] if params.get("orientation") == "portrait" else [{
            "id": "landscape-photo",
            "width": 1800,
            "height": 1200,
            "urls": {"regular": "https://images.unsplash.invalid/landscape.jpg"},
            "links": {"download_location": "https://api.unsplash.com/photos/landscape-photo/download"},
        }]
        return httpx.Response(200, json={"results": results}, request=httpx.Request("GET", url))
    return httpx.Response(200, json={}, request=httpx.Request("GET", url))


httpx.get = mock_unsplash_with_landscape_fallback
httpx.stream = mock_unsplash_stream
os.environ["UNSPLASH_ACCESS_KEY"] = "mock-unsplash-key"
try:
    prompt = "Scene: Antarctica snow radar, distant icy horizon. Genre direction: documentary."
    with tempfile.TemporaryDirectory() as workdir:
        landscape_path = Path(workdir) / "landscape-fallback.jpg"
        landscape_result = media_pipeline._download_unsplash_photo(prompt, landscape_path)
        assert landscape_path.read_bytes() == b"mock-unsplash-jpeg"
        assert landscape_result["visual_fallback"] is True
        assert "landscape or square" in landscape_result["reason"]
        assert unsplash_fallback_searches[0]["query"] == prompt
        assert unsplash_fallback_searches[0]["orientation"] == "portrait"
        assert unsplash_fallback_searches[1]["query"] == "antarctica snow radar"
        assert unsplash_fallback_searches[1]["orientation"] == "portrait"
        assert unsplash_fallback_searches[2] == {
            "query": "antarctica snow radar",
            "per_page": 10,
        }

    unsplash_fallback_searches.clear()
    httpx.get = lambda url, **kwargs: (
        unsplash_fallback_searches.append(dict(kwargs.get("params", {})))
        or httpx.Response(200, json={"results": []}, request=httpx.Request("GET", url))
    )
    with tempfile.TemporaryDirectory() as workdir:
        fallback_frame = Path(workdir) / "dark-fallback.jpg"
        fallback_result = media_pipeline._download_unsplash_photo(
            prompt,
            fallback_frame,
            format_length="short",
        )
        assert fallback_result["visual_fallback"] is True
        with media_pipeline.Image.open(fallback_frame) as image:
            assert image.size == (720, 1280)
        assert len(unsplash_fallback_searches) == 3
finally:
    httpx.get = real_httpx_get
    httpx.stream = real_httpx_stream
    os.environ["UNSPLASH_ACCESS_KEY"] = ""

real_edge_tts_configured = media_pipeline.edge_tts_is_configured
real_edge_renderer = media_pipeline._render_edge_tts
real_pexels_renderer = media_pipeline._download_pexels_photo
real_unsplash_renderer = media_pipeline._download_unsplash_photo
real_subprocess_run = media_pipeline.subprocess.run
real_post_asset = media_pipeline._post_asset


def mock_edge_tts_configured():
    return os.getenv("TTS_PROVIDER", "").strip().lower() == "edge"


edge_languages = []


def mock_edge_render(text, destination, language=None):
    assert text == SCRIPT["voiceover"]
    edge_languages.append(language)
    Path(destination).write_bytes(b"mock-mp3")


def mock_scene_photo(prompt, destination, *, on_heartbeat=None, format_length="short"):
    assert "9:16" in prompt
    if on_heartbeat:
        on_heartbeat()
    Path(destination).write_bytes(b"mock-jpeg")
    if on_heartbeat:
        on_heartbeat()
    return {"visual_fallback": False, "reason": None}


class MockLiveUploader:
    def upload(self, file_path, title, *, dry_run=False):
        assert file_path.is_file() and dry_run is False
        return "https://cdn.example.test/built-in-adapters.mp4"


def mock_ffmpeg_run(command, **kwargs):
    command_text = " ".join(command)
    assert "voiceover.mp3" in command_text
    assert "scene-01.jpg" in command_text or "scene-01.mp4" in command_text
    assert "scale=720:1280" in command_text
    Path(command[-1]).write_bytes(b"mock-mp4")


media_pipeline.edge_tts_is_configured = mock_edge_tts_configured
media_pipeline._render_edge_tts = mock_edge_render
media_pipeline._download_pexels_photo = mock_scene_photo
media_pipeline._download_unsplash_photo = mock_scene_photo
media_pipeline.subprocess.run = mock_ffmpeg_run
os.environ["TTS_PROVIDER"] = "edge"
os.environ["PEXELS_API_KEY"] = "mock-pexels-key"
try:
    media_agent_events = []
    rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
        SCRIPT,
        MockLiveUploader(),
        on_agent=lambda agent_id, status, latency_ms, detail: media_agent_events.append(
            (agent_id, status, latency_ms, detail)
        ),
    )
    assert rendered["status"] == "rendered" and rendered["media_url"].endswith(".mp4")
    media_agent_states = {
        agent_id: status
        for agent_id, status, _, _ in media_agent_events
        if status != "running"
    }
    assert media_agent_states == {
        "voiceover_producer": "completed",
        "scene_director": "completed",
        "caption_sync": "completed",
        "brand_compositor": "completed",
    }
    localized_script = {**SCRIPT, "language": "hi-IN"}
    media_pipeline.ConfiguredMediaRenderer().render_with_uploader(localized_script, MockLiveUploader())
    assert "hi-IN" in edge_languages
    os.environ["PEXELS_API_KEY"] = ""
    os.environ["UNSPLASH_ACCESS_KEY"] = "mock-unsplash-key"
    unsplash_rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
        SCRIPT,
        MockLiveUploader(),
    )
    assert unsplash_rendered["status"] == "rendered"

    def mock_scene_visual_fallback(prompt, destination, *, on_heartbeat=None, format_length="short"):
        if on_heartbeat:
            on_heartbeat()
        Path(destination).write_bytes(b"mock-dark-fallback")
        if on_heartbeat:
            on_heartbeat()
        return {
            "visual_fallback": True,
            "reason": "portrait searches were empty; generated dark fallback frame",
        }

    media_pipeline._download_unsplash_photo = mock_scene_visual_fallback
    visual_fallback_events = []
    media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
        SCRIPT,
        MockLiveUploader(),
        on_agent=lambda agent_id, status, latency_ms, detail: visual_fallback_events.append(
            (agent_id, status, latency_ms, detail)
        ),
    )
    assert any(
        event[0] == "scene_director"
        and isinstance(event[3], str)
        and event[3].startswith("visual_fallback:")
        for event in visual_fallback_events
    )

    video_asset_calls = []

    def mock_video_asset(endpoint, api_key, payload, destination, *, url_field):
        video_asset_calls.append((endpoint, payload, url_field))
        Path(destination).write_bytes(b"mock-video-b-roll")

    media_pipeline._post_asset = mock_video_asset
    os.environ["VIDEO_GEN_URL"] = "https://video.example.test/generate"
    os.environ["VIDEO_GEN_API_KEY"] = "mock-video-key"
    video_rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
        SCRIPT,
        MockLiveUploader(),
    )
    assert video_rendered["status"] == "rendered"
    assert len(video_asset_calls) == len(SCRIPT["scenes"])
    assert all(call[0] == "https://video.example.test/generate" for call in video_asset_calls)
    assert all(call[2] == "video_url" for call in video_asset_calls)
    media_pipeline._post_asset = real_post_asset
    os.environ["VIDEO_GEN_URL"] = ""
    os.environ["VIDEO_GEN_API_KEY"] = ""

    original_coverr_downloader = media_pipeline._download_coverr_video
    original_runway_downloader = media_pipeline._download_runway_video
    video_provider_calls = []
    runway_prompts = []

    def failed_coverr_scene(prompt, destination, *, topic="", on_heartbeat=None):
        video_provider_calls.append("coverr")
        return False, ["coverr HTTP 429: quota exceeded"]

    def successful_runway_scene(prompt, destination, *, on_heartbeat=None):
        video_provider_calls.append("runway")
        runway_prompts.append(prompt)
        Path(destination).write_bytes(b"mock-runway-b-roll")
        return True, None

    media_pipeline._download_coverr_video = failed_coverr_scene
    media_pipeline._download_runway_video = successful_runway_scene
    os.environ["VIDEO_PROVIDER"] = "auto"
    os.environ["COVERR_API_KEY"] = "mock-coverr-key"
    os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
    try:
        moving_rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
            SCRIPT,
            MockLiveUploader(),
            visual_style="documentary",
            genre="documentary",
        )
    finally:
        media_pipeline._download_coverr_video = original_coverr_downloader
        media_pipeline._download_runway_video = original_runway_downloader
        os.environ["VIDEO_PROVIDER"] = ""
        os.environ["COVERR_API_KEY"] = ""
        os.environ["RUNWAYML_API_SECRET"] = ""
    assert video_provider_calls == ["coverr", "runway"]
    assert moving_rendered["video_provider"] == "runway"
    assert moving_rendered["scene_video_providers"] == [{"scene": 1, "provider": "runway"}]
    assert moving_rendered["provider_errors"] == [{
        "scene": 1,
        "provider": "coverr",
        "reason": "coverr HTTP 429: quota exceeded",
    }]
    assert moving_rendered["scenes"][0]["provider"] == "runway"
    assert moving_rendered["scenes"][0]["error"] == "coverr HTTP 429: quota exceeded"
    assert "Shared visual anchor" in moving_rendered["scenes"][0]["prompt_used"]
    assert moving_rendered["animation_mode"] == "auto"
    assert moving_rendered["style_preset"] == "documentary"

    video_provider_calls.clear()
    runway_prompts.clear()
    os.environ["COVERR_API_KEY"] = "mock-coverr-key"
    os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
    media_pipeline._download_coverr_video = failed_coverr_scene
    media_pipeline._download_runway_video = successful_runway_scene
    try:
        generative_rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
            SCRIPT,
            MockLiveUploader(),
            visual_style="anime",
            animation_mode="generative",
            topic="ocean exploration",
        )
    finally:
        media_pipeline._download_coverr_video = original_coverr_downloader
        media_pipeline._download_runway_video = original_runway_downloader
        os.environ["COVERR_API_KEY"] = ""
        os.environ["RUNWAYML_API_SECRET"] = ""
    assert video_provider_calls == ["runway"] * len(runway_prompts)
    assert len(generative_rendered["scenes"]) == len(runway_prompts)
    assert all(
        "Shared visual anchor for every scene: ocean exploration" in prompt
        for prompt in runway_prompts
    )
    assert all(
        scene["provider"] == "runway"
        and scene["error"] is None
        and "prompt_used" in scene
        for scene in generative_rendered["scenes"]
    )
    generated_scene_duration = generative_rendered["duration_seconds"] / len(generative_rendered["scenes"])
    assert 3 <= generated_scene_duration <= 6

    def successful_coverr_scene(prompt, destination, *, topic="", on_heartbeat=None):
        video_provider_calls.append("coverr")
        Path(destination).write_bytes(b"mock-coverr-b-roll")
        return True, []

    def unexpected_runway_scene(*args, **kwargs):
        raise AssertionError("Explicit stock mode must not call Runway")

    video_provider_calls.clear()
    media_pipeline._download_coverr_video = successful_coverr_scene
    media_pipeline._download_runway_video = unexpected_runway_scene
    os.environ["COVERR_API_KEY"] = "mock-coverr-key"
    os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
    try:
        stock_rendered = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
            SCRIPT,
            MockLiveUploader(),
            visual_style="anime",
            animation_mode="stock",
            topic="ocean exploration",
        )
    finally:
        media_pipeline._download_coverr_video = original_coverr_downloader
        media_pipeline._download_runway_video = original_runway_downloader
        os.environ["COVERR_API_KEY"] = ""
        os.environ["RUNWAYML_API_SECRET"] = ""
    assert video_provider_calls == ["coverr"]
    assert stock_rendered["scenes"][0]["provider"] == "coverr"
    assert stock_rendered["scenes"][0]["error"] is None
    assert "prompt_used" in stock_rendered["scenes"][0]

    def failed_runway_scene(prompt, destination, *, on_heartbeat=None):
        return False, "runway HTTP 401: rejected key"

    media_pipeline._download_runway_video = failed_runway_scene
    os.environ["RUNWAYML_API_SECRET"] = "mock-runway-key"
    try:
        try:
            media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
                SCRIPT,
                MockLiveUploader(),
                visual_style="anime",
                animation_mode="generative",
                topic="ocean exploration",
            )
            raise AssertionError("Generative mode must not replace a failed Runway scene")
        except media_pipeline.MediaPipelineError as exc:
            assert "generative scene 1 failed" in str(exc)
            assert exc.scenes[0]["provider"] == "runway"
            assert "HTTP 401" in exc.scenes[0]["error"]
            assert "Shared visual anchor" in exc.scenes[0]["prompt_used"]
    finally:
        media_pipeline._download_runway_video = original_runway_downloader
        os.environ["RUNWAYML_API_SECRET"] = ""
finally:
    media_pipeline.edge_tts_is_configured = real_edge_tts_configured
    media_pipeline._render_edge_tts = real_edge_renderer
    media_pipeline._download_pexels_photo = real_pexels_renderer
    media_pipeline._download_unsplash_photo = real_unsplash_renderer
    media_pipeline.subprocess.run = real_subprocess_run
    media_pipeline._post_asset = real_post_asset
    os.environ["TTS_PROVIDER"] = ""
    os.environ["PEXELS_API_KEY"] = ""
    os.environ["UNSPLASH_ACCESS_KEY"] = ""
    os.environ["VIDEO_GEN_URL"] = ""
    os.environ["VIDEO_GEN_API_KEY"] = ""

real_temporary_directory = tempfile.TemporaryDirectory
real_edge_renderer = media_pipeline._render_edge_tts
real_pexels_renderer = media_pipeline._download_pexels_photo
real_subprocess_run = media_pipeline.subprocess.run
real_post_asset = media_pipeline._post_asset
temporary_paths = []


class TrackingTemporaryDirectory(real_temporary_directory):
    def __enter__(self):
        path = super().__enter__()
        temporary_paths.append(Path(path))
        return path


def failing_edge_render(text, destination, language=None):
    Path(destination).write_bytes(b"partial-mp3")
    raise media_pipeline.MediaPipelineError("edge TTS request failed (TimeoutError)", stage="tts")


def successful_edge_render(text, destination, language=None):
    Path(destination).write_bytes(b"mock-mp3")


def successful_pexels_render(prompt, destination):
    Path(destination).write_bytes(b"mock-jpeg")


def failing_ffmpeg(command, **kwargs):
    raise subprocess.CalledProcessError(7, command)


overlay_retry_calls = []


def timeout_then_drawtext_succeeds(command, **kwargs):
    overlay_retry_calls.append((command, kwargs))
    if len(overlay_retry_calls) == 1:
        Path(command[-1]).write_bytes(b"partial-overlay")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"], stderr=b"overlay stalled")
    assert Path(command[-1]).exists() is False
    Path(command[-1]).write_bytes(b"mock-mp4")


def timeout_with_stderr(command, **kwargs):
    Path(command[-1]).write_bytes(b"partial-mp4")
    raise subprocess.TimeoutExpired(
        command,
        kwargs["timeout"],
        stderr=b"frame=90 fps=0.2\nlast line: encoder ran out of memory",
    )


media_pipeline.tempfile.TemporaryDirectory = TrackingTemporaryDirectory
media_pipeline._render_edge_tts = failing_edge_render
os.environ["TTS_PROVIDER"] = "edge"
os.environ["PEXELS_API_KEY"] = "mock-pexels-key"
try:
    try:
        media_pipeline.ConfiguredMediaRenderer().render_with_uploader(SCRIPT, MockLiveUploader())
        raise AssertionError("Edge TTS failure was not raised")
    except media_pipeline.MediaPipelineError as exc:
        assert exc.stage == "tts"
    assert temporary_paths[-1].exists() is False

    media_pipeline._render_edge_tts = successful_edge_render
    media_pipeline._download_pexels_photo = successful_pexels_render
    media_pipeline.subprocess.run = failing_ffmpeg
    try:
        media_pipeline.ConfiguredMediaRenderer().render_with_uploader(SCRIPT, MockLiveUploader())
        raise AssertionError("FFmpeg non-zero exit was not raised")
    except media_pipeline.MediaPipelineError as exc:
        assert exc.stage == "ffmpeg"
        assert "exit_code=7" in str(exc)
        assert "image_overlay=active" in str(exc)
        assert "drawtext_fallback=failed" in str(exc)
    assert temporary_paths[-1].exists() is False

    overlay_retry_calls.clear()
    media_pipeline.subprocess.run = timeout_then_drawtext_succeeds
    os.environ["FFMPEG_TIMEOUT_SECONDS"] = "42"
    retry_steps = []
    fallback_render = media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
        SCRIPT,
        MockLiveUploader(),
        on_step=retry_steps.append,
    )
    assert fallback_render["status"] == "rendered"
    assert "ffmpeg_progress" in retry_steps
    assert len(overlay_retry_calls) == 2
    first_command, first_kwargs = overlay_retry_calls[0]
    fallback_command, fallback_kwargs = overlay_retry_calls[1]
    assert first_kwargs["timeout"] == fallback_kwargs["timeout"] == 42
    first_filter = first_command[first_command.index("-filter_complex") + 1]
    fallback_filter = fallback_command[fallback_command.index("-filter_complex") + 1]
    assert "overlay=" in first_filter and "drawtext=" in fallback_filter
    assert first_filter.count("overlay=") == 1 and first_filter.count("drawtext=") == 0
    assert fallback_filter.count("drawtext=") == 1 and fallback_filter.count("overlay=") == 0
    assert "text='Eaglebytes'" in fallback_filter
    assert all(name not in fallback_filter for name in ("Activepieces", "FFmpeg", "Multi-Agent"))
    assert fallback_command[fallback_command.index("-preset") + 1] == "ultrafast"
    assert fallback_command[fallback_command.index("-crf") + 1] == "27"
    assert fallback_command[fallback_command.index("-tune") + 1] == "fastdecode"
    assert fallback_command[fallback_command.index("-threads") + 1] == "1"
    assert fallback_command[fallback_command.index("-r") + 1] == "24"
    assert fallback_command[fallback_command.index("-pix_fmt") + 1] == "yuv420p"
    assert fallback_command[fallback_command.index("-movflags") + 1] == "+faststart"
    assert "stderr_tail=overlay stalled" in media_pipeline._ffmpeg_failure_detail(
        subprocess.TimeoutExpired(first_command, 42, stderr=b"overlay stalled")
    )
    assert temporary_paths[-1].exists() is False

    media_pipeline.subprocess.run = timeout_with_stderr
    render_agent_trace = []
    try:
        media_pipeline.ConfiguredMediaRenderer().render_with_uploader(
            SCRIPT,
            MockLiveUploader(),
            on_agent=lambda *entry: render_agent_trace.append(entry),
        )
        raise AssertionError("FFmpeg timeout was not raised")
    except media_pipeline.MediaPipelineError as exc:
        assert "encoder ran out of memory" in str(exc)
    assert render_agent_trace[-1][0:2] == ("brand_compositor", "failed")
    assert "encoder ran out of memory" in render_agent_trace[-1][3]
    assert temporary_paths[-1].exists() is False
finally:
    media_pipeline.tempfile.TemporaryDirectory = real_temporary_directory
    media_pipeline._render_edge_tts = real_edge_renderer
    media_pipeline._download_pexels_photo = real_pexels_renderer
    media_pipeline.subprocess.run = real_subprocess_run
    os.environ["TTS_PROVIDER"] = ""
    os.environ["PEXELS_API_KEY"] = ""
    os.environ["FFMPEG_TIMEOUT_SECONDS"] = ""

real_cloudinary_post = httpx.post
cloudinary_results = ["https://res.cloudinary.com/mock/video/upload/v1/generated.mp4"]


def mock_cloudinary_post(url, **kwargs):
    return httpx.Response(
        200,
        json={"secure_url": cloudinary_results[0]},
        request=httpx.Request("POST", url),
    )


httpx.post = mock_cloudinary_post
os.environ["CLOUDINARY_CLOUD_NAME"] = "mock-cloud"
os.environ["CLOUDINARY_API_KEY"] = "mock-key"
os.environ["CLOUDINARY_API_SECRET"] = "mock-secret"
os.environ["MEDIA_UPLOAD_URL"] = "https://legacy.example.test/upload"
os.environ["MEDIA_UPLOAD_API_KEY"] = "mock-legacy-key"
try:
    assert isinstance(storage_pipeline.get_uploader(), storage_pipeline.CloudinaryUploader)
    with tempfile.TemporaryDirectory() as workdir:
        video_path = Path(workdir) / "rendered.mp4"
        video_path.write_bytes(b"mock-mp4")
        cloudinary_url = storage_pipeline.CloudinaryUploader().upload(video_path, "A test video")
        assert cloudinary_url == cloudinary_results[0]
        cloudinary_results[0] = "https://res.cloudinary.com/mock/video/upload/v1/not-a-video.mov"
        try:
            storage_pipeline.CloudinaryUploader().upload(video_path, "A test video")
            raise AssertionError("Cloudinary accepted a non-MP4 URL")
        except storage_pipeline.StorageError:
            pass
finally:
    httpx.post = real_cloudinary_post
    for key in (
        "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET",
        "MEDIA_UPLOAD_URL", "MEDIA_UPLOAD_API_KEY",
    ):
        os.environ[key] = ""


def reply(status, payload):
    return lambda url, **kw: httpx.Response(status, json=payload, request=httpx.Request("POST", url))


real_post = httpx.post
db.Base.metadata.create_all(db.engine)
assert main._production_job_stale_seconds() == 600
os.environ["PRODUCTION_JOB_STALE_SECONDS"] = ""
assert main._production_job_stale_seconds() == 600
os.environ["PRODUCTION_JOB_STALE_SECONDS"] = "600"
with db.Session() as session:
    stale_job = db.ProductionJob(
        idempotency_key="stale-rendering-startup",
        niche="stale recovery test",
        platform="YouTube Shorts",
        dry_run=False,
        status="rendering",
        updated_at=db.utcnow() - timedelta(hours=1),
    )
    recent_job = db.ProductionJob(
        idempotency_key="recent-rendering-startup",
        niche="recent active job interrupted by startup",
        platform="YouTube Shorts",
        dry_run=False,
        status="rendering",
        updated_at=db.utcnow() - timedelta(seconds=30),
    )
    session.add_all((stale_job, recent_job))
    session.commit()

with TestClient(main.app) as client:
    def run(agent, **body):
        return client.post(f"/api/agents/{agent}/run", json=body, headers=AUTH)

    assert client.get("/health").json() == {"status": "ok", "database": "connected"}
    tenant_a_headers = {"Authorization": "Bearer tenant-a-key"}
    tenant_b_headers = {"Authorization": "Bearer tenant-b-key"}
    os.environ["TENANT_API_KEYS"] = json.dumps({
        "tenant-a-key": "tenant-a",
        "tenant-b-key": "tenant-b",
    })
    os.environ["OAUTH_ENCRYPTION_KEY"] = Fernet.generate_key().decode("ascii")
    os.environ["OAUTH_REDIRECT_BASE_URL"] = "http://backend.example.test"
    os.environ["FRONTEND_BASE_URL"] = "http://studio.example.test"
    assert set(main.OAUTH_PROVIDERS) == {"youtube", "instagram", "facebook", "linkedin"}
    assert main.AutoProduceInput(niche="test", platform="Facebook").platform == "Facebook"
    assert main.PipelineInput(topic="test", platform="Facebook", idempotency_key="facebook-test").platform == "Facebook"
    genre_values = {
        "auto", "cinematic_story", "documentary", "tech_business", "history_mystery",
        "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom",
    }
    style_values = {"real_cinematic", "3d_animated", "2d_cartoon", "motion_graphic"}
    length_values = {"short", "episode", "film"}
    for genre_value in genre_values:
        assert main.AutoProduceInput(niche="test", platform="Facebook", genre=genre_value).genre == genre_value
    for style_value in style_values:
        assert main.AutoProduceInput(niche="test", platform="Facebook", visual_style=style_value).visual_style == style_value
    for style_value in ("anime", "mythic", "sci_fi", "noir", "documentary"):
        assert main.AutoProduceInput(niche="test", platform="Facebook", visual_style=style_value).visual_style == style_value
    for mode_value in ("auto", "generative", "stock"):
        assert main.AutoProduceInput(
            niche="test",
            platform="Facebook",
            animation_mode=mode_value,
        ).animation_mode == mode_value
    for length_value in length_values:
        assert main.AutoProduceInput(niche="test", platform="Facebook", format_length=length_value).format_length == length_value
    for invalid_fields in (
        {"genre": "gardening"},
        {"visual_style": "cartoon"},
        {"format_length": "medium"},
    ):
        try:
            main.AutoProduceInput(niche="test", platform="Facebook", **invalid_fields)
            raise AssertionError(f"Invalid production option accepted: {invalid_fields}")
        except ValidationError:
            pass
    try:
        main.AutoProduceInput(niche="test", platform="TikTok")
        raise AssertionError("TikTok should no longer be accepted as a production platform")
    except ValidationError:
        pass
    try:
        main.PipelineInput(topic="test", platform="TikTok", idempotency_key="tiktok-test")
        raise AssertionError("TikTok should no longer be accepted as a pipeline platform")
    except ValidationError:
        pass
    assert client.get("/integrations/tiktok/connect", headers=tenant_a_headers).status_code == 404

    with db.Session() as session:
        account_a = db.ConnectedAccount(
            tenant_id="tenant-a",
            platform="youtube",
            external_account_id="tenant-a-channel",
            handle="@tenant-a",
            access_token_ciphertext=main._encrypt_oauth_token("tenant-a-secret"),
            refresh_token_ciphertext=main._encrypt_oauth_token("tenant-a-refresh-secret"),
        )
        account_b = db.ConnectedAccount(
            tenant_id="tenant-b",
            platform="youtube",
            external_account_id="tenant-b-channel",
            handle="@tenant-b",
            access_token_ciphertext=main._encrypt_oauth_token("tenant-b-secret"),
        )
        job_a = db.ProductionJob(
            tenant_id="tenant-a", idempotency_key="shared-key",
            niche="Tenant A topic", platform="YouTube Shorts",
        )
        job_b = db.ProductionJob(
            tenant_id="tenant-b", idempotency_key="shared-key",
            niche="Tenant B topic", platform="YouTube Shorts",
        )
        run_a = db.AgentRun(
            tenant_id="tenant-a", agent_name="content-script", status="success",
            input_payload={}, latency_ms=35,
        )
        content_a = db.ContentItem(
            tenant_id="tenant-a", title="Tenant A content",
            platform="YouTube Shorts", script_json={},
        )
        session.add_all((account_a, account_b, job_a, job_b, run_a, content_a))
        session.commit()
        account_a_id = account_a.id
        account_b_id = account_b.id
        job_a_id, job_b_id = job_a.id, job_b.id

    accounts_a = client.get("/integrations/accounts", headers=tenant_a_headers)
    accounts_b = client.get("/integrations/accounts", headers=tenant_b_headers)
    assert accounts_a.status_code == accounts_b.status_code == 200
    assert [row["handle"] for row in accounts_a.json()["accounts"]] == ["@tenant-a"]
    assert [row["handle"] for row in accounts_b.json()["accounts"]] == ["@tenant-b"]
    assert "tenant-a-secret" not in accounts_a.text and "access_token" not in accounts_a.text
    tenant_a_integrations = client.get("/integrations", headers=tenant_a_headers)
    assert tenant_a_integrations.status_code == 200
    tenant_a_platforms = {
        item["platform"]: item
        for item in tenant_a_integrations.json()["platforms"]
    }
    assert tenant_a_platforms["youtube"] == {
        "platform": "youtube", "status": "connected", "source": "oauth",
    }
    assert tenant_a_platforms["instagram"]["status"] == "not_connected"
    assert "tenant-a-secret" not in tenant_a_integrations.text

    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = "https://pieces.example.test/private-route"
    activepieces_integrations = client.get("/integrations", headers=tenant_b_headers)
    activepieces_platforms = {
        item["platform"]: item
        for item in activepieces_integrations.json()["platforms"]
    }
    assert activepieces_platforms["youtube"]["source"] == "oauth"
    assert all(
        activepieces_platforms[name]["status"] == "connected"
        and activepieces_platforms[name]["source"] == "activepieces"
        for name in ("instagram", "facebook", "linkedin")
    )
    assert "private-route" not in activepieces_integrations.text
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = ""

    os.environ["ACTIVEPIECES_LINKEDIN_WEBHOOK_URL"] = "https://pieces.example.test/linkedin-secret"
    platform_webhook_integrations = client.get("/integrations", headers=tenant_b_headers)
    platform_webhooks = {
        item["platform"]: item
        for item in platform_webhook_integrations.json()["platforms"]
    }
    assert platform_webhooks["linkedin"] == {
        "platform": "linkedin", "status": "connected", "source": "activepieces",
    }
    assert platform_webhooks["youtube"]["source"] == "oauth"
    assert all(
        platform_webhooks[name]["status"] == "not_connected"
        for name in ("instagram", "facebook")
    )
    assert "linkedin-secret" not in platform_webhook_integrations.text
    os.environ["ACTIVEPIECES_LINKEDIN_WEBHOOK_URL"] = ""
    assert client.get("/pipeline/auto-produce", headers=tenant_a_headers).json()["jobs"][0]["niche"] == "Tenant A topic"
    assert client.get("/pipeline/auto-produce", headers=tenant_b_headers).json()["jobs"][0]["niche"] == "Tenant B topic"
    assert client.get(f"/pipeline/auto-produce/{job_b_id}", headers=tenant_a_headers).status_code == 404
    assert client.patch(
        f"/pipeline/auto-produce/{job_b_id}/metrics",
        json={"views": 90},
        headers=tenant_a_headers,
    ).status_code == 404
    assert client.get("/api/content", headers=tenant_a_headers).json()[0]["title"] == "Tenant A content"
    assert client.get("/api/content", headers=tenant_b_headers).json() == []
    tenant_a_stats = client.get("/api/dashboard/stats", headers=tenant_a_headers).json()
    assert tenant_a_stats["total_runs"] == 1 and tenant_a_stats["content_items"] == 1
    assert tenant_a_stats["jobs"] == 1
    tenant_b_stats = client.get("/api/dashboard/stats", headers=tenant_b_headers).json()
    assert tenant_b_stats["total_runs"] == tenant_b_stats["content_items"] == 0
    assert tenant_b_stats["jobs"] == 1
    invalid_target = client.post(
        "/pipeline/auto-produce",
        json={
            "tenant_id": "tenant-b",
            "niche": "do not trust a body tenant",
            "platform": "YouTube Shorts",
            "target_account_ids": [account_b_id],
            "dry_run": True,
        },
        headers=tenant_a_headers,
    )
    assert invalid_target.status_code == 404
    assert client.delete(
        f"/integrations/youtube/accounts/{account_b_id}",
        headers=tenant_a_headers,
    ).status_code == 404

    with db.Session() as session:
        handoff_job = db.ProductionJob(
            tenant_id="tenant-a",
            idempotency_key="tenant-account-handoff",
            niche="tenant account payload test",
            platform="YouTube Shorts",
            dry_run=False,
        )
        session.add(handoff_job)
        session.commit()
        handoff_job_id = handoff_job.id
    real_send_to_activepieces = agents.send_to_activepieces
    original_webhook_url = os.environ.get("ACTIVEPIECES_WEBHOOK_URL")
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = "https://hooks.example.test/tenant"
    captured_handoffs = []
    agents.send_to_activepieces = lambda payload, url: (
        captured_handoffs.append((payload, url)) or {"status": "dispatched"}
    )
    try:
        handoff_result = main._handoff_produced_video(
            job_id=handoff_job_id,
            tenant_id="tenant-a",
            idempotency_key="tenant-account-handoff",
            target_account_ids=[account_a_id],
            platform="YouTube Shorts",
            publish_at=None,
            production={
                "selected_topic": "Tenant-specific publish",
                "script": {
                    "title": "Tenant-specific publish",
                    "description": "A test description",
                    "hashtags": ["#test"],
                    "pinned_comment": "Test",
                },
                "media_url": "https://cdn.example.test/tenant.mp4",
                "hook_score": 90,
                "retries_used": 0,
            },
        )
    finally:
        agents.send_to_activepieces = real_send_to_activepieces
        if original_webhook_url is None:
            os.environ.pop("ACTIVEPIECES_WEBHOOK_URL", None)
        else:
            os.environ["ACTIVEPIECES_WEBHOOK_URL"] = original_webhook_url
    assert handoff_result["dispatch_status"] == "sent"
    assert captured_handoffs[0][0]["target_accounts"] == [{
        "account_id": account_a_id,
        "platform": "youtube",
        "handle": "@tenant-a",
    }]
    assert "tenant-a-secret" not in json.dumps(captured_handoffs[0][0])

    os.environ["YOUTUBE_OAUTH_CLIENT_ID"] = "youtube-client"
    os.environ["YOUTUBE_OAUTH_CLIENT_SECRET"] = "youtube-client-secret"
    connect_response = client.get("/integrations/youtube/connect", headers=tenant_a_headers)
    assert connect_response.status_code == 200
    authorization_url = connect_response.json()["authorization_url"]
    from urllib.parse import parse_qs, urlparse
    query = parse_qs(urlparse(authorization_url).query)
    assert query["client_id"] == ["youtube-client"]
    assert query["redirect_uri"] == ["http://backend.example.test/integrations/youtube/callback"]
    oauth_state = query["state"][0]
    original_oauth_request = main.httpx.request
    oauth_http_calls = []

    def fake_oauth_request(method, url, **kwargs):
        oauth_http_calls.append((method, url, kwargs))
        if url == "https://oauth2.googleapis.com/token":
            token_payload = kwargs["data"]
            if token_payload.get("grant_type") == "refresh_token":
                return httpx.Response(200, json={
                    "access_token": "rotated-access-secret",
                    "refresh_token": "rotated-refresh-secret",
                    "expires_in": 3600,
                })
            return httpx.Response(200, json={
                "access_token": "oauth-access-secret",
                "refresh_token": "oauth-refresh-secret",
                "expires_in": 3600,
                "scope": "youtube.upload",
            })
        if url == "https://www.googleapis.com/youtube/v3/channels":
            return httpx.Response(200, json={
                "items": [{"id": "oauth-channel", "snippet": {"title": "@oauth-channel"}}],
            })
        raise AssertionError(f"Unexpected OAuth request URL: {url}")

    main.httpx.request = fake_oauth_request
    try:
        callback = client.get(
            "/integrations/youtube/callback",
            params={"code": "authorization-code", "state": oauth_state},
            headers=tenant_a_headers,
            follow_redirects=False,
        )
        assert callback.status_code == 303
        assert "integration_result=connected" in callback.headers["location"]
        replay = client.get(
            "/integrations/youtube/callback",
            params={"code": "authorization-code", "state": oauth_state},
            follow_redirects=False,
        )
        assert "integration_result=invalid_state" in replay.headers["location"]
        oauth_account = next(
            row for row in client.get("/integrations/accounts", headers=tenant_a_headers).json()["accounts"]
            if row["handle"] == "@oauth-channel"
        )
        assert "oauth-access-secret" not in json.dumps(oauth_account)
        with db.Session() as session:
            stored_oauth_account = session.get(db.ConnectedAccount, oauth_account["id"])
            assert "oauth-access-secret" not in stored_oauth_account.access_token_ciphertext
            assert main._decrypt_oauth_token(stored_oauth_account.access_token_ciphertext) == "oauth-access-secret"
        refreshed = client.post(
            f"/integrations/youtube/accounts/{oauth_account['id']}/refresh",
            headers=tenant_a_headers,
        )
        assert refreshed.status_code == 200
        assert refreshed.json()["account"]["status"] == "connected"
        assert "rotated-access-secret" not in refreshed.text
        disconnected = client.delete(
            f"/integrations/youtube/accounts/{oauth_account['id']}",
            headers=tenant_a_headers,
        )
        assert disconnected.json() == {"disconnected": True}
        assert all(call[1] for call in oauth_http_calls)
    finally:
        main.httpx.request = original_oauth_request

    os.environ["FACEBOOK_OAUTH_CLIENT_ID"] = "facebook-client"
    os.environ["FACEBOOK_OAUTH_CLIENT_SECRET"] = "facebook-client-secret"
    facebook_connect = client.get("/integrations/facebook/connect", headers=tenant_a_headers)
    assert facebook_connect.status_code == 200
    facebook_query = parse_qs(urlparse(facebook_connect.json()["authorization_url"]).query)
    assert facebook_query["client_id"] == ["facebook-client"]
    assert facebook_query["redirect_uri"] == ["http://backend.example.test/integrations/facebook/callback"]
    assert "pages_show_list" in facebook_query["scope"][0]
    facebook_oauth_state = facebook_query["state"][0]
    facebook_token_calls = []

    def fake_facebook_oauth_request(method, url, **kwargs):
        facebook_token_calls.append((method, url, kwargs))
        if url == "https://graph.facebook.com/v21.0/oauth/access_token":
            params = kwargs.get("params", {})
            return httpx.Response(200, json={
                "access_token": "facebook-refreshed-secret" if "fb_exchange_token" in params else "facebook-user-secret",
                "expires_in": 3600,
            })
        if url == "https://graph.facebook.com/v21.0/me/accounts":
            return httpx.Response(200, json={
                "data": [{
                    "id": "facebook-page-id",
                    "name": "Eaglebytes Page",
                    "access_token": "facebook-page-secret",
                }],
            })
        raise AssertionError(f"Unexpected Facebook OAuth request URL: {url}")

    main.httpx.request = fake_facebook_oauth_request
    try:
        facebook_callback = client.get(
            "/integrations/facebook/callback",
            params={"code": "facebook-authorization-code", "state": facebook_oauth_state},
            follow_redirects=False,
        )
        assert facebook_callback.status_code == 303
        assert "integration_result=connected" in facebook_callback.headers["location"]
        facebook_account = next(
            row for row in client.get("/integrations/accounts", headers=tenant_a_headers).json()["accounts"]
            if row["platform"] == "facebook"
        )
        assert facebook_account["handle"] == "Eaglebytes Page"
        assert "facebook-user-secret" not in json.dumps(facebook_account)
        assert "facebook-page-secret" not in json.dumps(facebook_account)
        refreshed_facebook = client.post(
            f"/integrations/facebook/accounts/{facebook_account['id']}/refresh",
            headers=tenant_a_headers,
        )
        assert refreshed_facebook.status_code == 200
        assert refreshed_facebook.json()["account"]["status"] == "connected"
        assert "facebook-refreshed-secret" not in refreshed_facebook.text
        assert any("fb_exchange_token" in call[2].get("params", {}) for call in facebook_token_calls)
    finally:
        main.httpx.request = original_oauth_request

    with db.Session() as session:
        recovered_job = session.query(db.ProductionJob).filter_by(
            idempotency_key="stale-rendering-startup"
        ).one()
        recent_job = session.query(db.ProductionJob).filter_by(
            idempotency_key="recent-rendering-startup"
        ).one()
        assert recovered_job.status == "failed"
        assert recovered_job.current_stage == "failed"
        assert recovered_job.stage_updated_at is not None
        assert recovered_job.error_message == "Job interrupted by server restart or render timeout"
        assert recent_job.status == "failed"
        assert recent_job.current_stage == "failed"
        assert recent_job.error_message == "Job interrupted by server restart or render timeout"

    timeout_now = db.utcnow()
    with db.Session() as session:
        timed_out_job = db.ProductionJob(
            idempotency_key="stale-rendering-reaper",
            niche="stale job reaper test",
            platform="YouTube Shorts",
            dry_run=False,
            status="rendering",
            updated_at=timeout_now - timedelta(minutes=11),
        )
        fresh_job = db.ProductionJob(
            idempotency_key="fresh-rendering-reaper",
            niche="fresh job reaper test",
            platform="YouTube Shorts",
            dry_run=False,
            status="rendering",
            updated_at=timeout_now - timedelta(seconds=30),
        )
        session.add_all((timed_out_job, fresh_job))
        session.commit()
    assert db.recover_stale_production_jobs(stale_after_seconds=600, now=timeout_now) == 1
    with db.Session() as session:
        assert session.query(db.ProductionJob).filter_by(
            idempotency_key="stale-rendering-reaper"
        ).one().status == "failed"
        assert session.query(db.ProductionJob).filter_by(
            idempotency_key="fresh-rendering-reaper"
        ).one().status == "rendering"
    columns = inspect(db.engine).get_columns("pipeline_runs")
    assert [column["name"] for column in columns] == [
        "id", "tenant_id", "idempotency_key", "topic_hash", "platform", "hook_score", "video_url",
        "status", "external_post_id", "views_24h", "created_at",
    ]
    assert "production_jobs" in inspect(db.engine).get_table_names()
    unique_columns = {
        tuple(constraint["column_names"])
        for constraint in inspect(db.engine).get_unique_constraints("pipeline_runs")
    }
    assert {
        ("tenant_id", "idempotency_key"),
        ("tenant_id", "topic_hash"),
    } <= unique_columns
    assert main._score_hook("Save 20% with this simple garden trick") == 100
    assert main._score_hook("Save 20 percent today by growing fresh herbs indoors in one small sunny kitchen garden") == 85
    assert main._score_hook("TBD") < 70
    normalized = agents.parse_script(json.dumps({
        **SCRIPT,
        "title": "A surprisingly detailed gardening title that is much too long",
        "hook": "One two three four five six seven eight nine ten eleven twelve thirteen",
        "voiceover": VOICEOVER + " " + VOICEOVER,
        "hashtags": ["gardening"],
    }))
    assert len(normalized["title"]) < 40
    assert len(normalized["hook"].split()) <= 12
    assert len(normalized["voiceover"].split()) == 110
    assert normalized["hook_duration_seconds"] == 3
    assert all("9:16" in scene["visual"] for scene in normalized["scenes"])
    assert all(scene["on_screen_caption"] for scene in normalized["scenes"])
    assert 4 <= len(normalized["hashtags"]) <= 6 and normalized["hashtags"][0] == "#Shorts"
    assert normalized["description"] and normalized["pinned_comment"]
    mojibake_script = agents.parse_script(json.dumps({
        **SCRIPT,
        "hook": "âthey can fix this",
        "voiceover": VOICEOVER.replace("surprising", "â»ï¸ð±"),
        "description": "FranÃ§ais",
        "caption": "A âthey tip",
        "hashtags": ["#FranÃ§ais"],
        "scenes": [{
            **SCRIPT["scenes"][0],
            "on_screen_caption": "âthey can start",
        }],
    }))
    normalized_text = json.dumps(mojibake_script, ensure_ascii=False)
    assert "âthey" not in normalized_text and "â»ï¸ð±" not in normalized_text
    assert "FranÃ§ais" not in normalized_text
    assert mojibake_script["hook"] == "they can fix this"
    assert mojibake_script["description"] == "Français"
    assert "âthey" not in mojibake_script["scenes"][0]["on_screen_caption"]
    try:
        agents.parse_script('{"title":"Missing scenes"}')
        raise AssertionError("parse_script accepted a script with no scenes")
    except agents.AgentError:
        pass
    assert client.get("/api/runs").status_code == 401
    assert client.get("/api/runs", headers=AUTH).json() == []
    assert client.get("/api/agents").status_code == 401
    agent_config = client.get("/api/agents", headers=AUTH).json()
    assert [agent["name"] for agent in agent_config["agents"]] == list(main.AGENTS)
    assert agent_config["platform_flags"] == {
        "ENABLE_IG": True,
        "ENABLE_YT": True,
        "ENABLE_FB": False,
        "ENABLE_LI": False,
    }
    assert agent_config["webhook_configured"] is False
    initial_production_status = client.get("/api/production-status", headers=AUTH).json()
    assert initial_production_status["storage_configured"] is False
    assert initial_production_status["tts_provider"] is None
    assert initial_production_status["visual_provider"] is None
    assert initial_production_status["pexels_configured"] is False
    assert initial_production_status["unsplash_configured"] is False
    assert initial_production_status["coverr_configured"] is False
    assert initial_production_status["runway_configured"] is False
    assert initial_production_status["video_provider"] == "auto"
    missing_by_component = {
        item["component"]: item for item in initial_production_status["missing"]
    }
    assert missing_by_component["storage"]["options"][0]["required_env"] == ["CLOUDINARY_URL"]
    assert missing_by_component["storage"]["options"][1]["required_env"] == [
        "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET",
    ]
    assert missing_by_component["storage"]["options"][2]["required_env"] == [
        "MEDIA_UPLOAD_URL", "MEDIA_UPLOAD_API_KEY",
    ]
    assert missing_by_component["tts"]["options"][0]["required_env"] == [
        "MEDIA_TTS_URL", "MEDIA_TTS_API_KEY",
    ]
    assert missing_by_component["tts"]["options"][1]["required_env"] == ["TTS_PROVIDER"]
    assert missing_by_component["tts"]["options"][1]["required_values"] == {"TTS_PROVIDER": "edge"}
    assert [option["required_env"] for option in missing_by_component["visuals"]["options"]] == [
        ["MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY"],
        ["PEXELS_API_KEY"],
        ["UNSPLASH_ACCESS_KEY"],
        ["COVERR_API_KEY"],
        ["RUNWAYML_API_SECRET"],
        ["VIDEO_GEN_URL", "VIDEO_GEN_API_KEY"],
    ]
    assert client.get("/api/production-status").status_code == 401

    os.environ["N8N_WEBHOOK_URL"] = "https://n8n.invalid/secret-path"
    assert client.get("/api/agents", headers=AUTH).json()["webhook_configured"] is False
    os.environ["N8N_WEBHOOK_URL"] = ""
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = " https://pieces.invalid/secret-path "
    webhook_config = client.get("/api/agents", headers=AUTH).json()
    assert webhook_config["webhook_configured"] is True
    assert "secret-path" not in json.dumps(webhook_config)
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = " \t "
    assert client.get("/api/agents", headers=AUTH).json()["webhook_configured"] is False
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = ""

    os.environ["API_ACCESS_TOKEN"] = "  t \r\n"
    assert client.get("/api/runs", headers=AUTH).status_code == 200
    os.environ["API_ACCESS_TOKEN"] = "t"
    assert client.get("/api/dashboard/stats", headers=AUTH).json()["success_rate"] is None
    assert run("nope", topic="x").status_code == 404
    assert run("content-script").status_code == 422
    assert run("optimization", content_item_id=999).status_code == 404

    missing = run("content-script", topic="x")
    assert missing.status_code == 200
    assert missing.json()["status"] == "success"
    assert missing.json()["output_result"]["provider"] == "deterministic_fallback"

    os.environ["GROQ_API_KEY"] = "k"
    agents.httpx.post = reply(429, {"error": "rate limited"})
    rate_limited_fallback = run("content-script", topic="x")
    assert rate_limited_fallback.status_code == 200
    assert rate_limited_fallback.json()["output_result"]["provider"] == "deterministic_fallback"
    agents.httpx.post = reply(200, {"choices": [{"message": {"content": "not json"}}]})
    malformed_fallback = run("content-script", topic="x")
    assert malformed_fallback.status_code == 200
    assert malformed_fallback.json()["output_result"]["provider"] == "deterministic_fallback"
    agents.httpx.post = reply(200, {"choices": [{"message": {"content": json.dumps(SCRIPT)}}]})
    made = run("content-script", topic="x").json()
    item_id = made["output_result"]["content_item_id"]
    assert made["status"] == "success" and made["latency_ms"] >= 0
    assert run("optimization", content_item_id=item_id).status_code == 200
    assert run("trend-research", topic="x").json()["output_result"]["live_web"] is False

    os.environ["N8N_WEBHOOK_URL"] = "https://n8n.invalid/secret-path"

    def timeout(url, **kw):
        raise httpx.ConnectTimeout("boom")

    agents.httpx.post = timeout
    timed_out = run("n8n-publish", content_item_id=item_id)
    assert timed_out.status_code == 504 and "secret-path" not in timed_out.text
    agents.httpx.post = reply(200, {"ok": True})
    assert run("n8n-publish", content_item_id=item_id).status_code == 200
    agents.httpx.post = real_post

    items = client.get("/api/content", headers=AUTH).json()
    assert len(items) == 5 and any(item["status"] == "sent" for item in items)
    totals = client.get("/api/dashboard/stats", headers=AUTH).json()
    assert (totals["total_runs"], totals["successful_runs"], totals["failed_runs"]) == (8, 7, 1), totals
    assert totals["success_rate"] == 87.5 and totals["content_items"] == 5

    preflight = client.options("/api/runs", headers={"Origin": "https://frontend-livc.vercel.app", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"})
    assert preflight.headers["access-control-allow-origin"] == "https://frontend-livc.vercel.app"
    preflight = client.options("/api/runs", headers={"Origin": "https://multi-agent-ai-automation.vercel.app", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"})
    assert preflight.headers["access-control-allow-origin"] == "https://multi-agent-ai-automation.vercel.app"
    patch_preflight = client.options(
        "/pipeline/auto-produce/1/metrics",
        headers={
            "Origin": "https://multi-agent-ai-automation.vercel.app",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert patch_preflight.headers["access-control-allow-methods"].find("PATCH") >= 0

    pipeline_path = "/pipeline/run"
    disabled = client.post(pipeline_path, json={
        "topic": "Disabled pipeline topic", "platform": "Facebook", "idempotency_key": "disabled-1",
    }, headers=AUTH)
    assert disabled.status_code == 200
    disabled_body = disabled.json()
    assert disabled_body["status"] == "failed" and not disabled_body["webhook_dispatched"]
    duplicate = client.post(pipeline_path, json={
        "topic": "  DISABLED   pipeline topic ", "platform": "Facebook", "idempotency_key": "disabled-2",
    }, headers=AUTH).json()
    assert duplicate["deduplicated"] and duplicate["run_id"] == disabled_body["run_id"]
    assert client.post(pipeline_path, json={
        "topic": "Another topic", "platform": "Reels", "idempotency_key": "bad-platform",
    }, headers=AUTH).status_code == 422

    os.environ["ENABLE_IG"] = "true"
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = "https://pieces.invalid/hook"
    generated = {
        **SCRIPT,
        "title": "T",
        "hook": "Save 20% with this simple garden trick",
        "scenes": [{"visual": "v", "voiceover": VOICEOVER, "on_screen_caption": "Try this tip"}],
    }
    real_content_script = agents.content_script
    webhook_payloads = []
    agents.content_script = lambda topic, platform, **kwargs: {"script": generated}

    def webhook_reply(url, **kwargs):
        webhook_payloads.append(kwargs["json"])
        return httpx.Response(200, json={"status": "rendered", "video_url": "https://media.example/video.mp4"}, request=httpx.Request("POST", url))

    agents.httpx.post = webhook_reply
    result = client.post(pipeline_path, json={
        "topic": "Home gardening", "platform": "Instagram Reels", "idempotency_key": "garden-1",
        "media_url": "https://media.example/garden.mp4", "publish_at": "2026-12-25T10:00:00+05:30",
    }, headers=AUTH).json()
    assert result["status"] == "rendered" and result["hook_score"] >= 70
    assert result["dry_run"] is True and result["webhook_dispatched"] is True
    assert result["dispatch_status"] == "sent" and result["dispatch_reason"] is None
    assert webhook_payloads[0]["dry_run"] is True
    assert set(webhook_payloads[0]) == {
        "content_item_id", "idempotency_key", "topic_hash", "title", "description", "hashtags",
        "media_url", "platform", "publish_at", "pinned_comment", "status", "hook_score",
        "dry_run", "video_url", "external_post_id", "script",
        "post_type", "genre", "visual_style", "format_length", "narrative_mode", "series_id",
        "episode_number", "world_consistency", "caption",
    }
    assert webhook_payloads[0]["media_url"] == "https://media.example/garden.mp4"
    assert webhook_payloads[0]["publish_at"] == "2026-12-25T04:30:00Z"
    assert webhook_payloads[0]["title"] == webhook_payloads[0]["script"]["title"]
    assert webhook_payloads[0]["description"] == webhook_payloads[0]["script"]["description"]
    assert webhook_payloads[0]["hashtags"] == webhook_payloads[0]["script"]["hashtags"]
    assert client.post(pipeline_path, json={
        "topic": "home   gardening", "platform": "Instagram Reels", "idempotency_key": "garden-2",
    }, headers=AUTH).json()["deduplicated"] is True
    assert client.post(pipeline_path, json={
        "topic": "Different topic", "platform": "Instagram Reels", "idempotency_key": "garden-1",
    }, headers=AUTH).json()["deduplicated"] is True

    before_missing_media = len(webhook_payloads)
    missing_media = client.post(pipeline_path, json={
        "topic": "A script without media", "platform": "Instagram Reels", "idempotency_key": "no-media",
        "media_url": "   ",
    }, headers=AUTH).json()
    assert missing_media["status"] == "pending"
    assert missing_media["dispatch_status"] == "ready_for_media"
    assert missing_media["webhook_dispatched"] is False
    assert len(webhook_payloads) == before_missing_media
    assert client.get("/api/content", headers=AUTH).json()[0]["script_json"]["voiceover"]

    unconfigured_render = client.post(pipeline_path, json={
        "topic": "Unconfigured auto render", "platform": "Instagram Reels",
        "idempotency_key": "auto-render-unconfigured", "auto_render": True,
    }, headers=AUTH).json()
    assert unconfigured_render["dispatch_status"] == "ready_for_media"
    assert len(webhook_payloads) == before_missing_media

    real_is_configured = media_pipeline.is_configured
    real_render_script = media_pipeline.render_script
    media_pipeline.is_configured = lambda: True
    media_pipeline.render_script = lambda script: {
        "status": "rendered",
        "media_url": "https://media.example/auto-rendered.mp4",
        "reason": None,
        "dry_run": False,
    }
    auto_render = client.post(pipeline_path, json={
        "topic": "Auto render gardening idea", "platform": "Instagram Reels",
        "idempotency_key": "auto-render", "auto_render": True,
    }, headers=AUTH)
    assert auto_render.status_code == 200
    auto_run = auto_render.json()
    assert auto_run["dispatch_status"] == "rendering"
    auto_status = client.get(f"/pipeline/runs/{auto_run['run_id']}", headers=AUTH).json()
    assert auto_status["media_url"] == "https://media.example/video.mp4"
    assert auto_status["dispatch_status"] == "sent"
    assert auto_status["dispatch_reason"] is None
    assert webhook_payloads[-1]["media_url"] == "https://media.example/auto-rendered.mp4"
    assert set(webhook_payloads[-1]) == set(webhook_payloads[0])
    media_pipeline.is_configured = real_is_configured
    media_pipeline.render_script = real_render_script

    generated = {
        **SCRIPT,
        "title": "T",
        "hook": "TBD",
        "scenes": [{"visual": "v", "voiceover": VOICEOVER, "on_screen_caption": "Try this tip"}],
    }
    call_count = []
    agents.content_script = lambda topic, platform, **kwargs: (call_count.append(1) or {"script": generated})
    hook_failed = client.post(pipeline_path, json={
        "topic": "A topic with an unusable hook", "platform": "Instagram Reels",
        "idempotency_key": "hook-failed", "dry_run": False, "auto_render": True,
    }, headers=AUTH).json()
    assert hook_failed["status"] == "hook_failed" and hook_failed["hook_score"] < 70
    assert hook_failed["retries_used"] == 2 and len(call_count) == 3
    assert hook_failed["webhook_dispatched"] is False
    assert hook_failed["dispatch_status"] == "skipped"
    assert "below the required threshold" in hook_failed["dispatch_reason"]
    assert len(webhook_payloads) == before_missing_media + 1

    agents.content_script = real_content_script
    agents.httpx.post = real_post
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = ""
    os.environ["ENABLE_IG"] = "false"

    class MockCloudinaryUploader:
        def upload(self, file_path, title, *, dry_run=False):
            assert dry_run is True
            production_mocks["uploads"] += 1
            production_mocks["upload_title"] = title
            return "https://cdn.example.test/mock-production.mp4"

    production_mocks = {"renders": 0, "uploads": 0}
    mock_uploader = MockCloudinaryUploader()
    real_get_uploader = storage_pipeline.get_uploader
    real_dry_run_render = production_pipeline.DryRunMediaProducer.render_and_upload
    real_send_to_activepieces = agents.send_to_activepieces

    def mock_render(self, script, uploader):
        production_mocks["renders"] += 1
        return {
            "status": "mock_rendered",
            "media_url": uploader.upload(Path("mock-production.mp4"), script["title"], dry_run=True),
            "duration_seconds": 32,
        }

    storage_pipeline.get_uploader = lambda *, dry_run=False: mock_uploader
    production_pipeline.DryRunMediaProducer.render_and_upload = mock_render
    agents.send_to_activepieces = lambda *args, **kwargs: (_ for _ in ()).throw(
        AssertionError("Strict dry-run must not call Activepieces")
    )
    with db.Session() as session:
        pipeline_count_before_dry_run = session.query(db.PipelineRun).count()
    production_response = client.post("/pipeline/auto-produce", json={
        "niche": "beginner home gardening",
        "platform": "Instagram Reels",
        "idempotency_key": "safe-auto-production-1",
        "dry_run": True,
        "publish_at": "2026-12-25T10:00:00+05:30",
        "genre": "documentary",
        "visual_style": "motion_graphic",
        "format_length": "episode",
        "narrative_mode": "episode",
        "series_id": "garden-series",
        "episode_number": 3,
        "world_consistency": "The host never appears; recurring garden is a small urban balcony.",
    }, headers=AUTH)
    assert production_response.status_code == 200
    production_job_id = production_response.json()["job"]["job_id"]
    assert production_response.json()["job"]["dry_run"] is True
    assert client.get("/pipeline/auto-produce/999999", headers=AUTH).status_code == 404
    assert client.get("/pipeline/auto-produce/999999").status_code == 401
    completed_job = client.get(
        f"/pipeline/auto-produce/{production_job_id}", headers=AUTH
    ).json()["job"]
    assert completed_job["status"] == "completed", completed_job
    assert completed_job["language"] == "en-US"
    assert completed_job["genre"] == "documentary"
    assert completed_job["visual_style"] == "motion_graphic"
    assert completed_job["format_length"] == "episode"
    assert completed_job["narrative_mode"] == "episode"
    assert completed_job["world_consistency"] == "The host never appears; recurring garden is a small urban balcony."
    assert completed_job["result"]["genre"] == "documentary"
    assert completed_job["result"]["format_length"] == "episode"
    assert (
        completed_job["views"],
        completed_job["likes"],
        completed_job["shares"],
        completed_job["comments"],
        completed_job["estimated_earnings_usd"],
    ) == (0, 0, 0, 0, 0.0)
    assert completed_job["current_stage"] == "completed"
    assert completed_job["stage_updated_at"] and completed_job["updated_at"]
    assert completed_job["media_url"] == "https://cdn.example.test/mock-production.mp4"
    assert completed_job["result"]["handoff"]["dispatch_status"] == "skipped"
    assert "Dry-run is enabled" in completed_job["result"]["handoff"]["dispatch_reason"]
    assert completed_job["script"]["description"] and completed_job["script"]["hashtags"], completed_job["script"]
    assert completed_job["script"]["seo_title"] == completed_job["script"]["title"]
    assert len(completed_job["script"]["hook_candidates"]) == 3
    assert completed_job["result"]["hook_score"] >= 70
    assert completed_job["result"]["retries_used"] == 0
    assert len(completed_job["result"]["research"]["trending_angles"]) == 3
    trace = completed_job["result"]["agent_trace"]
    assert [entry["agent_id"] for entry in trace] == list(production_pipeline.AGENT_ROLES)
    trace_by_id = {entry["agent_id"]: entry for entry in trace}
    assert all(trace_by_id[agent_id]["status"] == "done" for agent_id in (
        "trend_scout", "competitor_analyzer", "topic_ranker", "hook_writer",
        "script_architect", "retention_optimizer",
    ))
    assert all(trace_by_id[agent_id]["status"] == "skipped" for agent_id in (
        "voiceover_producer", "caption_sync", "scene_director", "brand_compositor",
        "publish_dispatcher", "analytics_tracker",
    ))
    assert all({"agent_id", "role", "status", "latency_ms"} <= entry.keys() for entry in trace)
    assert all(entry["status"] in {"idle", "skipped", "running", "done", "failed"} for entry in trace)
    assert completed_job["publish_at"] == "2026-12-25T04:30:00Z"
    recent_jobs_response = client.get("/pipeline/auto-produce?limit=10", headers=AUTH)
    assert recent_jobs_response.status_code == 200
    recent_job = next(
        job for job in recent_jobs_response.json()["jobs"]
        if job["job_id"] == production_job_id
    )
    assert recent_job["current_stage"] == "completed" and recent_job["stage_updated_at"]
    assert recent_jobs_response.json()["totals"]["jobs"] >= 1

    assert recent_jobs_response.json()["totals"]["views"] == 0
    assert client.patch(
        f"/pipeline/auto-produce/{production_job_id}/metrics",
        json={"views": 1200},
    ).status_code == 401
    assert client.patch(
        f"/pipeline/auto-produce/{production_job_id}/metrics",
        json={"views": -1},
        headers=AUTH,
    ).status_code == 422
    assert client.patch(
        f"/pipeline/auto-produce/{production_job_id}/metrics",
        json={},
        headers=AUTH,
    ).status_code == 422
    patched_metrics = client.patch(
        f"/pipeline/auto-produce/{production_job_id}/metrics",
        json={
            "views": 1200,
            "likes": 95,
            "shares": 14,
            "comments": 7,
            "estimated_earnings_usd": 3.25,
        },
        headers=AUTH,
    )
    assert patched_metrics.status_code == 200
    assert patched_metrics.json()["job"]["views"] == 1200
    assert patched_metrics.json()["job"]["estimated_earnings_usd"] == 3.25
    metric_stats = client.get("/api/dashboard/stats", headers=AUTH).json()
    assert metric_stats["jobs"] >= 1
    assert (
        metric_stats["published"],
        metric_stats["views"],
        metric_stats["likes"],
        metric_stats["shares"],
        metric_stats["comments"],
        metric_stats["estimated_earnings_usd"],
    ) == (0, 1200, 95, 14, 7, 3.25)
    recent_metrics = client.get("/pipeline/auto-produce?limit=10", headers=AUTH).json()["totals"]
    assert recent_metrics["views"] == 1200 and recent_metrics["estimated_earnings_usd"] == 3.25
    assert client.get("/pipeline/auto-produce").status_code == 401
    duplicate_job = client.post("/pipeline/auto-produce", json={
        "niche": "a different niche is ignored by idempotency",
        "platform": "Instagram Reels",
        "idempotency_key": "safe-auto-production-1",
        "dry_run": True,
    }, headers=AUTH).json()["job"]
    assert duplicate_job["job_id"] == production_job_id and duplicate_job["deduplicated"] is True
    assert production_mocks["renders"] == 1 and production_mocks["uploads"] == 1
    assert production_mocks["upload_title"] == completed_job["script"]["title"]
    with db.Session() as session:
        assert session.query(db.PipelineRun).count() == pipeline_count_before_dry_run

    original_score_hook = main._score_hook
    main._score_hook = lambda _hook: 60
    try:
        warning_response = client.post("/pipeline/auto-produce", json={
            "niche": "cinematic nature documentary",
            "platform": "YouTube Shorts",
            "idempotency_key": "borderline-hook-warning",
            "dry_run": True,
        }, headers=AUTH)
    finally:
        main._score_hook = original_score_hook
    assert warning_response.status_code == 200
    warning_job_id = warning_response.json()["job"]["job_id"]
    warning_job = client.get(
        f"/pipeline/auto-produce/{warning_job_id}", headers=AUTH
    ).json()["job"]
    assert warning_job["status"] == "completed"
    warning_trace = {
        entry["agent_id"]: entry for entry in warning_job["result"]["agent_trace"]
    }["retention_optimizer"]
    assert warning_trace["status"] == "done"
    assert warning_trace["hook_quality_warning"] is True
    assert "60/100" in warning_trace["detail"]

    localized_response = client.post("/pipeline/auto-produce", json={
        "niche": "beginner home gardening",
        "platform": "Instagram Reels",
        "language": "hi-IN",
        "idempotency_key": "safe-auto-production-hi-in",
        "dry_run": True,
    }, headers=AUTH)
    assert localized_response.status_code == 200
    localized_job_id = localized_response.json()["job"]["job_id"]
    localized_job = client.get(
        f"/pipeline/auto-produce/{localized_job_id}", headers=AUTH
    ).json()["job"]
    assert localized_job["language"] == "hi-IN"
    assert localized_job["script"]["language"] == "hi-IN"

    class BadHookScriptProvider:
        def __init__(self):
            self.calls = 0

        def create_script(self, topic, platform, research):
            self.calls += 1
            return agents.parse_script(json.dumps({**SCRIPT, "hook": "TBD"}))

    class UnexpectedRenderer:
        def render_and_upload(self, script, uploader):
            raise AssertionError("Media production must stop after failed hook validation")

    bad_hook_provider = BadHookScriptProvider()
    try:
        production_pipeline.run_production(
            "test niche",
            "Instagram Reels",
            dry_run=True,
            hook_scorer=main._score_hook,
            research_provider=production_pipeline.MockResearchProvider(),
            script_provider=bad_hook_provider,
            media_producer=UnexpectedRenderer(),
            uploader=mock_uploader,
        )
        raise AssertionError("Production accepted a hook below the required score")
    except production_pipeline.HookValidationError as exc:
        assert exc.hook_score < 70 and exc.retries_used == 2
        assert f"{exc.hook_score}/100" in str(exc)
        assert "70/100" in str(exc)
        assert "50/100" in str(exc)
    assert bad_hook_provider.calls == 3

    class CandidateScriptProvider:
        def create_script(self, topic, platform, research):
            return agents.parse_script(json.dumps({
                **SCRIPT,
                "hook": "Quick tips for planting",
                "hook_candidates": [
                    "Quick tips for planting",
                    "Grow three herbs in one pot",
                    "A simple guide to gardening",
                ],
            }))

    class CandidateMediaProducer:
        def render_and_upload(self, script, uploader):
            return {"status": "rendered", "media_url": "https://cdn.example.test/candidate.mp4"}

    candidate_result = production_pipeline.run_production(
        "home gardening",
        "YouTube Shorts",
        dry_run=True,
        hook_scorer=main._score_hook,
        research_provider=production_pipeline.MockResearchProvider(),
        script_provider=CandidateScriptProvider(),
        media_producer=CandidateMediaProducer(),
        uploader=mock_uploader,
    )
    assert candidate_result["script"]["hook"] == "Grow three herbs in one pot"
    assert candidate_result["hook_score"] >= 70
    assert candidate_result["script"]["seo_title"] == candidate_result["script"]["title"]
    assert candidate_result["agent_trace"][5]["status"] == "completed"
    borderline_result = production_pipeline.run_production(
        "home gardening",
        "YouTube Shorts",
        dry_run=True,
        hook_scorer=lambda _hook: 60,
        research_provider=production_pipeline.MockResearchProvider(),
        script_provider=CandidateScriptProvider(),
        media_producer=CandidateMediaProducer(),
        uploader=mock_uploader,
    )
    borderline_optimizer = next(
        entry for entry in borderline_result["agent_trace"]
        if entry["agent_id"] == "retention_optimizer"
    )
    assert borderline_result["hook_score"] == 60
    assert borderline_optimizer["status"] == "completed"
    assert borderline_optimizer["hook_quality_warning"] is True
    assert "60/100" in borderline_optimizer["detail"]
    assert "70/100" in borderline_optimizer["detail"]
    storage_pipeline.get_uploader = real_get_uploader
    production_pipeline.DryRunMediaProducer.render_and_upload = real_dry_run_render
    agents.send_to_activepieces = real_send_to_activepieces

    original_ffmpeg_available = main._ffmpeg_available
    original_production_worker = main._run_production_job
    original_send_to_activepieces = agents.send_to_activepieces
    main._ffmpeg_available = lambda: True
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = "https://pieces.invalid/preflight"
    os.environ["ENABLE_IG"] = "true"
    os.environ["GEMINI_API_KEY"] = "mock-research-key"
    preflight_response = client.post("/pipeline/auto-produce", json={
        "niche": "preflight-only topic",
        "platform": "Instagram Reels",
        "idempotency_key": "missing-provider-preflight",
        "dry_run": False,
    }, headers=AUTH)
    assert preflight_response.status_code == 503
    preflight_body = preflight_response.json()
    assert "configure one option" in preflight_body["detail"].lower()
    preflight_missing = {
        item["component"]: item for item in preflight_body["missing"]
    }
    assert set(preflight_missing) == {"storage", "tts", "visuals"}
    assert preflight_missing["storage"]["options"][0]["missing_env"] == ["CLOUDINARY_URL"]
    assert preflight_missing["tts"]["options"][0]["missing_env"] == [
        "MEDIA_TTS_URL", "MEDIA_TTS_API_KEY",
    ]
    assert preflight_missing["tts"]["options"][1]["missing_env"] == ["TTS_PROVIDER"]
    assert preflight_missing["tts"]["options"][1]["required_values"] == {"TTS_PROVIDER": "edge"}
    assert [option["required_env"] for option in preflight_missing["visuals"]["options"]] == [
        ["MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY"],
        ["PEXELS_API_KEY"],
        ["UNSPLASH_ACCESS_KEY"],
        ["COVERR_API_KEY"],
        ["RUNWAYML_API_SECRET"],
        ["VIDEO_GEN_URL", "VIDEO_GEN_API_KEY"],
    ]
    with db.Session() as session:
        assert session.query(db.ProductionJob).filter_by(
            idempotency_key="missing-provider-preflight"
        ).count() == 0

    os.environ["CLOUDINARY_CLOUD_NAME"] = "mock-cloud"
    os.environ["CLOUDINARY_API_KEY"] = "mock-key"
    os.environ["CLOUDINARY_API_SECRET"] = "mock-secret"
    os.environ["TTS_PROVIDER"] = "edge"
    os.environ["PEXELS_API_KEY"] = "mock-pexels-key"
    os.environ["WATERMARK_POSITION"] = "bottom-left"
    built_in_status = client.get("/api/production-status", headers=AUTH).json()
    assert built_in_status["watermark_text"] == "Eaglebytes"
    assert built_in_status["watermark_position"] == "top-right"
    assert built_in_status["storage_configured"] is True
    assert built_in_status["tts_configured"] is True and built_in_status["tts_provider"] == "edge"
    assert built_in_status["visuals_configured"] is True
    assert built_in_status["pexels_configured"] is True and built_in_status["visual_provider"] == "pexels"
    assert built_in_status["production_configured"] is True and built_in_status["missing"] == []
    os.environ["PEXELS_API_KEY"] = ""
    os.environ["UNSPLASH_ACCESS_KEY"] = "mock-unsplash-key"
    unsplash_status = client.get("/api/production-status", headers=AUTH).json()
    assert unsplash_status["visuals_configured"] is True
    assert unsplash_status["unsplash_configured"] is True
    assert unsplash_status["visual_provider"] == "unsplash"
    assert unsplash_status["production_configured"] is True and unsplash_status["missing"] == []
    os.environ["UNSPLASH_ACCESS_KEY"] = ""
    for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET", "TTS_PROVIDER", "PEXELS_API_KEY"):
        os.environ[key] = ""
    os.environ["WATERMARK_POSITION"] = ""

    os.environ["CLOUDINARY_CLOUD_NAME"] = "mock-cloud"
    os.environ["CLOUDINARY_API_KEY"] = "mock-key"
    os.environ["CLOUDINARY_API_SECRET"] = "mock-secret"
    os.environ["MEDIA_TTS_URL"] = "https://tts.example.test/speech"
    os.environ["MEDIA_TTS_API_KEY"] = "mock-tts-key"
    os.environ["MEDIA_VISUAL_URL"] = "https://visual.example.test/image"
    os.environ["MEDIA_VISUAL_API_KEY"] = "mock-visual-key"
    ready_status = client.get("/api/production-status", headers=AUTH).json()
    assert ready_status["production_configured"] is True
    assert ready_status["tts_provider"] == "http"
    assert ready_status["visual_provider"] == "http"
    assert ready_status["missing"] == []

    queued_live_jobs = []
    main._run_production_job = lambda job_id: queued_live_jobs.append(job_id)
    agents.send_to_activepieces = lambda *args, **kwargs: (_ for _ in ()).throw(
        AssertionError("Readiness-only request must not call Activepieces")
    )
    os.environ["DRY_RUN"] = "true"
    live_ready_response = client.post("/pipeline/auto-produce", json={
        "niche": "preflight-only topic",
        "platform": "Instagram Reels",
        "idempotency_key": "ready-provider-preflight",
        "dry_run": False,
        "visual_style": "anime",
        "animation_mode": "generative",
    }, headers=AUTH)
    os.environ["DRY_RUN"] = ""
    assert live_ready_response.status_code == 200
    ready_job = live_ready_response.json()["job"]
    assert ready_job["dry_run"] is False and queued_live_jobs == [ready_job["job_id"]]
    assert ready_job["visual_style"] == "anime"
    assert ready_job["animation_mode"] == "generative"
    assert ready_job["style_anchor"].startswith("Shared visual anchor for every scene:")
    with db.Session() as session:
        persisted_ready_job = session.get(db.ProductionJob, ready_job["job_id"])
        assert persisted_ready_job.style_anchor == ready_job["style_anchor"]
    assert main.AutoProduceInput.model_validate({
        "niche": "default live mode",
        "platform": "Instagram Reels",
    }).dry_run is False
    assert len(ready_job["result"]["agent_trace"]) == 12
    assert all(item["status"] == "idle" for item in ready_job["result"]["agent_trace"])

    real_live_research = production_pipeline.LiveResearchProvider.research
    real_live_script = production_pipeline.LiveScriptProvider.create_script
    real_configured_media = production_pipeline.ConfiguredMediaProducer.render_and_upload
    real_storage_uploader = storage_pipeline.get_uploader
    live_handoff_payloads = []
    stage_snapshots = []

    def capture_production_stage(label, expected):
        with db.Session() as session:
            snapshot_job = session.get(db.ProductionJob, ready_job["job_id"])
            assert snapshot_job.current_stage == expected
            assert snapshot_job.stage_updated_at is not None
            stage_snapshots.append(label)

    def mock_live_research(self, niche, platform):
        capture_production_stage("researching", "researching")
        return {
            "selected_topic": "mocked live pipeline topic",
            "angle_summary": "A fully mocked live-mode production path.",
            "trending_angles": [
                {"topic": "Mock topic 1", "angle": "Mock angle 1"},
                {"topic": "Mock topic 2", "angle": "Mock angle 2"},
                {"topic": "Mock topic 3", "angle": "Mock angle 3"},
            ],
            "competitor_analysis": {
                "winning_hook_patterns": ["Specific outcome"],
                "avoid_cliches": ["Unsupported claim"],
            },
            "video_context": {},
        }

    def mock_live_script(self, topic, platform, research):
        capture_production_stage("scripting", "scripting")
        return agents.parse_script(json.dumps({**SCRIPT, "title": "Mocked Live Pipeline"}))

    def mock_configured_render(
        self,
        script,
        uploader,
        *,
        on_step=None,
        on_agent=None,
        animation_mode="auto",
        topic="",
        style_anchor="",
    ):
        assert style_anchor == ready_job["style_anchor"]
        agent_for_stage = {
            "tts": "voiceover_producer",
            "visuals": "scene_director",
            "ffmpeg": "brand_compositor",
        }
        if on_agent:
            on_agent("caption_sync", "running", None, None)
            on_agent("caption_sync", "completed", 1, None)
        for stage in ("tts", "visuals", "ffmpeg", "upload"):
            on_step(f"{stage}_start")
            agent_id = agent_for_stage.get(stage)
            if on_agent and agent_id:
                on_agent(agent_id, "running", None, None)
            capture_production_stage(stage, stage)
            on_step(f"{stage}_done")
            if on_agent and agent_id:
                on_agent(agent_id, "completed", 1, None)
        return {
            "status": "rendered",
            "media_url": "https://cdn.example.test/mock-live-production.mp4",
            "duration_seconds": 36,
            "video_provider": "runway",
            "scene_video_providers": [{"scene": 1, "provider": "runway"}],
            "animation_mode": animation_mode,
            "style_anchor": style_anchor,
            "style_preset": "anime",
            "scenes": [{
                "scene": 1,
                "provider": "runway",
                "error": None,
                "prompt_used": "mocked Runway scene prompt",
            }],
            "provider_errors": [{
                "scene": 1,
                "provider": "coverr",
                "reason": "coverr HTTP 429: quota exceeded",
            }],
        }

    def mock_activepieces(payload, webhook_url):
        capture_production_stage("webhook", "webhook")
        return {"status": "mock accepted"}

    production_pipeline.LiveResearchProvider.research = mock_live_research
    production_pipeline.LiveScriptProvider.create_script = mock_live_script
    production_pipeline.ConfiguredMediaProducer.render_and_upload = mock_configured_render
    storage_pipeline.get_uploader = lambda *, dry_run=False: MockLiveUploader()
    agents.send_to_activepieces = lambda payload, webhook_url: (
        live_handoff_payloads.append((payload, webhook_url)) or mock_activepieces(payload, webhook_url)
    )
    try:
        original_production_worker(ready_job["job_id"])
    finally:
        production_pipeline.LiveResearchProvider.research = real_live_research
        production_pipeline.LiveScriptProvider.create_script = real_live_script
        production_pipeline.ConfiguredMediaProducer.render_and_upload = real_configured_media
        storage_pipeline.get_uploader = real_storage_uploader
        agents.send_to_activepieces = original_send_to_activepieces
    completed_live_job = client.get(
        f"/pipeline/auto-produce/{ready_job['job_id']}", headers=AUTH
    ).json()["job"]
    assert completed_live_job["status"] == "completed"
    assert completed_live_job["current_stage"] == "completed"
    assert completed_live_job["result"]["handoff"]["dispatch_status"] == "sent"
    assert completed_live_job["result"]["media_url"] == "https://cdn.example.test/mock-live-production.mp4"
    assert completed_live_job["video_provider"] == "runway"
    assert completed_live_job["animation_mode"] == "generative"
    assert completed_live_job["style_preset"] == "anime"
    assert completed_live_job["style_anchor"] == ready_job["style_anchor"]
    assert completed_live_job["scenes"] == [{
        "scene": 1,
        "provider": "runway",
        "error": None,
        "prompt_used": "mocked Runway scene prompt",
    }]
    assert completed_live_job["scene_video_providers"] == [{"scene": 1, "provider": "runway"}]
    assert completed_live_job["provider_errors"] == [{
        "scene": 1,
        "provider": "coverr",
        "reason": "coverr HTTP 429: quota exceeded",
    }]
    live_trace = {entry["agent_id"]: entry for entry in completed_live_job["result"]["agent_trace"]}
    assert len(live_trace) == 12
    assert all(live_trace[agent_id]["status"] == "done" for agent_id in (
        "trend_scout", "competitor_analyzer", "topic_ranker", "hook_writer",
        "script_architect", "retention_optimizer", "voiceover_producer", "caption_sync",
        "scene_director", "brand_compositor", "publish_dispatcher",
    ))
    assert live_trace["analytics_tracker"]["status"] == "skipped"
    assert len(live_handoff_payloads) == 1
    assert live_handoff_payloads[0][0]["dry_run"] is False
    assert live_handoff_payloads[0][0]["media_url"].endswith(".mp4")
    assert live_handoff_payloads[0][1] == "https://pieces.invalid/preflight"
    assert stage_snapshots == [
        "researching", "scripting", "tts", "visuals", "ffmpeg", "upload", "webhook",
    ]
    assert client.get("/api/dashboard/stats", headers=AUTH).json()["published"] == 0
    with db.Session() as session:
        posted_job = session.get(db.ProductionJob, ready_job["job_id"])
        posted_run = session.get(db.PipelineRun, posted_job.pipeline_run_id)
        posted_run.status = "posted"
        posted_run.external_post_id = "mock-platform-post"
        session.commit()
    assert client.get("/api/dashboard/stats", headers=AUTH).json()["published"] == 1

    def create_failure_job(key):
        with db.Session() as session:
            job = db.ProductionJob(
                idempotency_key=key,
                niche="mocked stage failure",
                platform="YouTube Shorts",
                dry_run=False,
                status="rendering",
            )
            session.add(job)
            session.commit()
            return job.id

    original_run_production = production_pipeline.run_production

    def run_until_stage_failure(stage, failure):
        def fake_run_production(*args, on_stage, on_step, on_agent, **kwargs):
            on_stage("rendering")
            on_step(f"{stage}_start")
            stage_agent = {
                "tts": "voiceover_producer",
                "visuals": "scene_director",
                "caption_sync": "caption_sync",
                "ffmpeg": "brand_compositor",
            }.get(stage)
            if stage_agent:
                on_agent(stage_agent, "running", None, None)
            raise failure

        job_id = create_failure_job(f"{stage}-stage-failure")
        production_pipeline.run_production = fake_run_production
        try:
            original_production_worker(job_id)
        finally:
            production_pipeline.run_production = original_run_production
        return job_id

    ffmpeg_failure_id = run_until_stage_failure(
        "ffmpeg",
        media_pipeline.MediaPipelineError("ffmpeg failed (exit_code=1)", stage="ffmpeg"),
    )
    with db.Session() as session:
        failed_ffmpeg_job = session.get(db.ProductionJob, ffmpeg_failure_id)
        assert failed_ffmpeg_job.status == "failed"
        assert failed_ffmpeg_job.current_stage == "failed"
        assert failed_ffmpeg_job.stage_updated_at is not None
        assert failed_ffmpeg_job.error_message == "ffmpeg failed (exit_code=1)"
        ffmpeg_trace = {entry["agent_id"]: entry for entry in failed_ffmpeg_job.result_json["agent_trace"]}
        assert ffmpeg_trace["brand_compositor"]["status"] == "failed"

    tts_timeout_id = run_until_stage_failure("tts", TimeoutError("do not expose token=secret"))
    with db.Session() as session:
        failed_tts_job = session.get(db.ProductionJob, tts_timeout_id)
        assert failed_tts_job.status == "failed"
        assert failed_tts_job.error_message == "tts timed out"
        assert "secret" not in failed_tts_job.error_message

    scripting_failure_id = create_failure_job("scripting-diagnostic-failure")

    def fail_during_scripting(*args, on_stage, on_agent, **kwargs):
        on_stage("scripting")
        on_agent("script_architect", "running", None, None)
        failure = agents.AgentError("malformed model response", 502)
        failure.scripting_diagnostics = [{
            "status_code": 502,
            "error_type": "AgentError",
            "snippet": "malformed model response",
        }]
        raise failure

    production_pipeline.run_production = fail_during_scripting
    try:
        original_production_worker(scripting_failure_id)
    finally:
        production_pipeline.run_production = original_run_production
    with db.Session() as session:
        failed_scripting_job = session.get(db.ProductionJob, scripting_failure_id)
        assert failed_scripting_job.status == "failed"
        assert "status_code" in failed_scripting_job.error_message
        assert "AgentError" in failed_scripting_job.error_message
        scripting_trace = {
            entry["agent_id"]: entry
            for entry in failed_scripting_job.result_json["agent_trace"]
        }
        assert scripting_trace["script_architect"]["status"] == "failed"
        assert "malformed model response" in scripting_trace["script_architect"]["detail"]

    os.environ["ENABLE_IG"] = "false"
    disabled_platform_response = client.post("/pipeline/auto-produce", json={
        "niche": "disabled platform preflight",
        "platform": "Instagram Reels",
        "idempotency_key": "disabled-platform-preflight",
        "dry_run": False,
    }, headers=AUTH)
    assert disabled_platform_response.status_code == 503
    disabled_platform_missing = disabled_platform_response.json()["missing"]
    assert disabled_platform_missing[0]["component"] == "platform"
    assert disabled_platform_missing[0]["options"][0]["missing_env"] == ["ENABLE_IG"]
    assert len(queued_live_jobs) == 1

    for invalid_schedule in (
        {"mode": "cron", "timezone": "Not/A_Timezone", "slots": ["09:00"]},
        {"mode": "cron", "timezone": "Asia/Kolkata", "slots": []},
        {"mode": "cron", "timezone": "Asia/Kolkata", "slots": ["25:00"]},
        {"mode": "cron", "timezone": "Asia/Kolkata", "slots": ["09:00"], "run_at_iso": "2030-01-01T10:00:00Z"},
    ):
        try:
            main.ScheduleInput(**invalid_schedule)
            raise AssertionError(f"Invalid schedule accepted: {invalid_schedule}")
        except ValidationError:
            pass
    planner_headers = tenant_a_headers
    fifteen_day_plan = client.post("/schedule/generate-plan", headers=planner_headers, json={
        "niche": "planner fifteen day topic",
        "platform": "YouTube Shorts",
        "days": 15,
        "start_date": "2030-01-01",
        "slots": ["09:30"],
        "content_mix": ["video", "image"],
    })
    assert fifteen_day_plan.status_code == 200, fifteen_day_plan.text
    fifteen_day_result = fifteen_day_plan.json()
    assert fifteen_day_result["days"] == 15
    assert fifteen_day_result["total_posts"] == 15
    fifteen_day_posts = fifteen_day_result["scheduled_posts"]
    assert [post["post_type"] for post in fifteen_day_posts] == [
        "video" if index % 2 == 0 else "image" for index in range(15)
    ]
    assert len({post["idempotency_key"] for post in fifteen_day_posts}) == 15
    repeated_fifteen_day_plan = client.post(
        "/schedule/generate-plan",
        headers=planner_headers,
        json={
            "niche": "planner fifteen day topic",
            "platform": "YouTube Shorts",
            "days": 15,
            "start_date": "2030-01-01",
            "slots": ["09:30"],
            "content_mix": ["video", "image"],
        },
    )
    assert repeated_fifteen_day_plan.status_code == 200
    assert repeated_fifteen_day_plan.json()["deduplicated"] == 15

    multi_platform_plan = client.post("/schedule/generate-plan", headers=planner_headers, json={
        "niche": "multi-platform planner topic",
        "platforms": ["Facebook", "LinkedIn"],
        "days": 2,
        "start_date": "2031-01-01",
        "slots": ["09:30"],
        "content_mix": ["video", "image"],
    })
    assert multi_platform_plan.status_code == 200, multi_platform_plan.text
    multi_platform_posts = multi_platform_plan.json()["scheduled_posts"]
    assert len(multi_platform_posts) == 4
    assert {post["platform"] for post in multi_platform_posts} == {"Facebook", "LinkedIn"}
    assert len({post["idempotency_key"] for post in multi_platform_posts}) == 4
    repeated_multi_platform_plan = client.post("/schedule/generate-plan", headers=planner_headers, json={
        "niche": "multi-platform planner topic",
        "platforms": ["Facebook", "LinkedIn"],
        "days": 2,
        "start_date": "2031-01-01",
        "slots": ["09:30"],
        "content_mix": ["video", "image"],
    })
    assert repeated_multi_platform_plan.status_code == 200
    assert repeated_multi_platform_plan.json()["deduplicated"] == 4

    weekday_plan = client.post("/schedule/generate-plan", headers=planner_headers, json={
        "niche": "weekday filter topic",
        "platform": "Facebook",
        "days": 7,
        "start_date": "2030-01-01",
        "end_date": "2030-01-07",
        "days_of_week": ["mon", "wed", "fri"],
        "slots": ["10:00"],
        "content_mix": ["image"],
    })
    assert weekday_plan.status_code == 200, weekday_plan.text
    assert weekday_plan.json()["total_posts"] == 3
    assert [post["post_type"] for post in weekday_plan.json()["scheduled_posts"]] == ["image"] * 3
    assert [
        post["next_run_at"][:10]
        for post in weekday_plan.json()["scheduled_posts"]
    ] == ["2030-01-02", "2030-01-04", "2030-01-07"]

    for invalid_range in (
        {"start_date": "2030-01-10", "end_date": "2030-01-09"},
        {"start_date": "2030-01-01", "end_date": "2030-04-01"},
    ):
        invalid_plan = client.post("/schedule/generate-plan", headers=planner_headers, json={
            "niche": "invalid range topic",
            "platform": "YouTube Shorts",
            "days": 7,
            "slots": ["09:30"],
            **invalid_range,
        })
        assert invalid_plan.status_code == 422, invalid_plan.text

    scheduled_for = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    scheduled_response = client.post("/pipeline/scheduled-posts", json={
        "niche": "scheduled gardening post",
        "platform": "Facebook",
        "idempotency_key": "tenant-scheduled-post",
        "dry_run": True,
        "schedule": {"mode": "cron", "timezone": "Asia/Kolkata", "run_at_iso": scheduled_for},
        "post_type": "image",
        "visual_style": "documentary",
        "animation_mode": "stock",
        "caption": "A scheduled tip",
        "hashtags": ["#gardening"],
    }, headers=tenant_a_headers)
    assert scheduled_response.status_code == 200, scheduled_response.text
    scheduled_post = scheduled_response.json()["scheduled_post"]
    scheduled_id = scheduled_post["scheduled_post_id"]
    assert scheduled_post["post_type"] == "image"
    assert scheduled_post["visual_style"] == "documentary"
    assert scheduled_post["animation_mode"] == "stock"
    assert scheduled_post["status"] == "scheduled"
    assert client.get("/pipeline/scheduled-posts", headers=tenant_b_headers).json()["scheduled_posts"] == []
    assert client.post(f"/pipeline/scheduled-posts/{scheduled_id}/pause", headers=tenant_b_headers).status_code == 404
    assert client.post(f"/pipeline/scheduled-posts/{scheduled_id}/pause", headers=tenant_a_headers).json()["scheduled_post"]["status"] == "paused"
    assert client.post(f"/pipeline/scheduled-posts/{scheduled_id}/resume", headers=tenant_a_headers).json()["scheduled_post"]["status"] == "scheduled"
    assert client.delete(f"/pipeline/scheduled-posts/{scheduled_id}", headers=tenant_a_headers).json()["scheduled_post"]["status"] == "cancelled"

    due_payload = main.AutoProduceInput(
        niche="scheduled queue worker test",
        platform="Facebook",
        idempotency_key="scheduled-queue-worker-test",
        dry_run=True,
        visual_style="anime",
        animation_mode="generative",
        schedule=main.ScheduleInput(mode="queue"),
    )
    with db.Session.begin() as session:
        due_post = db.ScheduledPost(
            tenant_id="tenant-a",
            idempotency_key="scheduled-queue-worker-test",
            schedule_json={"mode": "queue", "timezone": "Asia/Kolkata"},
            payload_json=due_payload.model_dump(mode="json", exclude={"schedule"}),
            status="queued",
            next_run_at=main.utcnow() - timedelta(seconds=1),
        )
        session.add(due_post)
        session.flush()
        due_post_id = due_post.id

    original_scheduled_worker = main._run_production_job
    scheduled_worker_calls = []

    def complete_scheduled_job(job_id):
        scheduled_worker_calls.append(job_id)
        with db.Session.begin() as session:
            scheduled_job = session.get(db.ProductionJob, job_id)
            assert scheduled_job.animation_mode == "generative"
            assert scheduled_job.visual_style == "anime"
            assert scheduled_job.style_anchor.startswith("Shared visual anchor for every scene:")
            scheduled_job.status = "completed"

    main._run_production_job = complete_scheduled_job
    try:
        assert main._claim_due_scheduled_posts(tenant_id="tenant-a") == [due_post_id]
        main._execute_scheduled_post(due_post_id)
    finally:
        main._run_production_job = original_scheduled_worker
    with db.Session() as session:
        completed_scheduled_post = session.get(db.ScheduledPost, due_post_id)
        completed_scheduled_job = session.get(db.ProductionJob, completed_scheduled_post.last_job_id)
        assert completed_scheduled_post.status == "completed"
        assert completed_scheduled_post.last_job_status == "completed"
        assert completed_scheduled_job.dry_run is True
        assert scheduled_worker_calls == [completed_scheduled_job.id]

    with db.Session() as session:
        session.add_all((
            db.ProductionJob(
                tenant_id="tenant-a", idempotency_key="episode-prior-1", niche="series",
                platform="Facebook", status="completed", series_id="garden-series", episode_number=1,
                script_json={"title": "Episode One", "description": "Prepare the soil"},
            ),
            db.ProductionJob(
                tenant_id="tenant-a", idempotency_key="episode-prior-2", niche="series",
                platform="Facebook", status="completed", series_id="garden-series", episode_number=2,
                script_json={"title": "Episode Two", "description": "Plant the seeds"},
            ),
            db.ProductionJob(
                tenant_id="tenant-b", idempotency_key="episode-other-tenant", niche="series",
                platform="Facebook", status="completed", series_id="garden-series", episode_number=2,
                script_json={"title": "Other tenant", "description": "Not visible"},
            ),
        ))
        session.commit()
    prior_episode_context = main._episode_summaries("tenant-a", "garden-series", 3)
    assert [entry["episode_number"] for entry in prior_episode_context] == [1, 2]
    assert [entry["summary"] for entry in prior_episode_context] == ["Prepare the soil", "Plant the seeds"]
    assert main._episode_summaries("tenant-a", "garden-series", 1) == []

    class CapturingEpisodeScriptProvider:
        def __init__(self):
            self.prior_episodes = None
            self.story_metadata = None

        def create_script(self, topic, platform, research):
            self.prior_episodes = research["prior_episode_summaries"]
            self.story_metadata = {
                key: research[key]
                for key in ("genre", "visual_style", "format_length", "world_consistency")
            }
            return production_pipeline.MockScriptProvider().create_script(topic, platform, research)

    image_video_calls = []

    class MockImageProducer:
        def render_and_upload(self, script, uploader, **options):
            image_video_calls.append((
                "image", options.get("visual_style"), options.get("genre"),
                options.get("format_length"),
            ))
            return {"status": "mock_image", "media_url": "https://cdn.example.test/post.png"}

    class MockVideoProducer:
        def render_and_upload(self, script, uploader):
            image_video_calls.append(("video", None, None, None))
            return {"status": "mock_video", "media_url": "https://cdn.example.test/post.mp4"}

    original_image_producer = production_pipeline.DryRunImageMediaProducer
    original_video_producer = production_pipeline.DryRunMediaProducer
    production_pipeline.DryRunImageMediaProducer = MockImageProducer
    production_pipeline.DryRunMediaProducer = MockVideoProducer
    episode_script_provider = CapturingEpisodeScriptProvider()
    try:
        image_result = production_pipeline.run_production(
            "gardening", "Facebook", dry_run=True, post_type="image",
            genre="cartoon_kids", visual_style="2d_cartoon", format_length="short",
            narrative_mode="episode", episode_summaries=prior_episode_context,
            world_consistency="A gentle animated garden world with one recurring robin.",
            script_provider=episode_script_provider, research_provider=production_pipeline.MockResearchProvider(),
            uploader=object(),
        )
        video_result = production_pipeline.run_production(
            "gardening", "Facebook", dry_run=True, post_type="video",
            genre="horror_thriller", visual_style="3d_animated", format_length="film",
            script_provider=production_pipeline.MockScriptProvider(),
            research_provider=production_pipeline.MockResearchProvider(), uploader=object(),
        )
    finally:
        production_pipeline.DryRunImageMediaProducer = original_image_producer
        production_pipeline.DryRunMediaProducer = original_video_producer
    assert image_result["post_type"] == "image" and image_result["media_url"].endswith(".png")
    assert video_result["post_type"] == "video" and video_result["media_url"].endswith(".mp4")
    assert image_video_calls == [("image", "2d_cartoon", "cartoon_kids", "short"), ("video", None, None, None)]
    assert episode_script_provider.prior_episodes == prior_episode_context
    assert episode_script_provider.story_metadata == {
        "genre": "cartoon_kids",
        "visual_style": "2d_cartoon",
        "format_length": "short",
        "world_consistency": "A gentle animated garden world with one recurring robin.",
    }
    assert video_result["genre"] == "horror_thriller"
    assert video_result["visual_style"] == "3d_animated"
    assert video_result["format_length"] == "film"

    main._run_production_job = original_production_worker
    main._ffmpeg_available = original_ffmpeg_available
    agents.send_to_activepieces = original_send_to_activepieces

print("OK", db.engine.dialect.name, db.engine.dialect.driver)
