"""Recent YouTube Shorts discovery and engagement-velocity ranking."""
import os
import re
from datetime import datetime, timedelta, timezone

import httpx

YOUTUBE_API_ROOT = "https://www.googleapis.com/youtube/v3"
ISO_DURATION = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$"
)


class DiscoveryError(Exception):
    """Raised when YouTube discovery cannot return usable results."""


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def duration_seconds(value: str) -> float | None:
    match = ISO_DURATION.fullmatch(value or "")
    if not match:
        return None
    parts = {name: float(number or 0) for name, number in match.groupdict().items()}
    return parts["days"] * 86400 + parts["hours"] * 3600 + parts["minutes"] * 60 + parts["seconds"]


def rank_video_details(
    videos: list[dict],
    *,
    topic: str,
    now: datetime | None = None,
    recent_days: int = 7,
) -> list[dict]:
    current_time = _utc(now or datetime.now(timezone.utc))
    cutoff = current_time - timedelta(days=recent_days)
    ranked = []

    for video in videos:
        try:
            video_id = video["id"]
            snippet = video["snippet"]
            statistics = video["statistics"]
            published_at = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
            published_at = _utc(published_at)
            duration = duration_seconds(video["contentDetails"]["duration"])
            views = int(statistics.get("viewCount", 0))
            likes = int(statistics.get("likeCount", 0))
            comments = int(statistics.get("commentCount", 0))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue

        if duration is None or duration > 60 or published_at < cutoff or published_at > current_time:
            continue

        elapsed_hours = max((current_time - published_at).total_seconds() / 3600, 1 / 60)
        views_per_hour = views / elapsed_hours
        engagement_ratio = (likes + comments) / views if views else 0.0
        velocity_score = views_per_hour * (1 + engagement_ratio)
        title = str(snippet.get("title", "")).strip()
        ranked.append({
            "video_id": video_id,
            "title": title,
            "url": f"https://www.youtube.com/shorts/{video_id}",
            "channel_title": str(snippet.get("channelTitle", "")).strip(),
            "views": views,
            "published_at": published_at.isoformat().replace("+00:00", "Z"),
            "views_per_hour": round(views_per_hour, 2),
            "engagement_ratio": round(engagement_ratio, 6),
            "velocity_score": round(velocity_score, 2),
            "angle_summary": (
                f"Study the hook, pacing, and visual progression in this reference; "
                f"create a distinct original concept for {topic!r} without reusing its wording."
            ),
        })

    return sorted(ranked, key=lambda item: item["velocity_score"], reverse=True)


def discover_youtube_shorts(
    topic: str,
    *,
    api_key: str | None = None,
    now: datetime | None = None,
    recent_days: int = 7,
) -> list[dict]:
    key = (api_key if api_key is not None else os.getenv("YOUTUBE_API_KEY", "")).strip()
    if not key:
        raise DiscoveryError("YOUTUBE_API_KEY is not configured")

    current_time = _utc(now or datetime.now(timezone.utc))
    published_after = (current_time - timedelta(days=recent_days)).isoformat().replace("+00:00", "Z")
    try:
        search_response = httpx.get(
            f"{YOUTUBE_API_ROOT}/search",
            params={
                "part": "snippet",
                "q": topic,
                "type": "video",
                "videoDuration": "short",
                "publishedAfter": published_after,
                "order": "viewCount",
                "maxResults": 50,
            },
            headers={"X-Goog-Api-Key": key},
            timeout=20,
        )
        if search_response.status_code in (403, 429):
            raise DiscoveryError(f"YouTube Data API quota or access limit (HTTP {search_response.status_code})")
        search_response.raise_for_status()
        search_data = search_response.json()
        video_ids = [
            item.get("id", {}).get("videoId")
            for item in search_data.get("items", [])
            if item.get("id", {}).get("videoId")
        ]
        if not video_ids:
            return []

        detail_response = httpx.get(
            f"{YOUTUBE_API_ROOT}/videos",
            params={
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(video_ids),
            },
            headers={"X-Goog-Api-Key": key},
            timeout=20,
        )
        if detail_response.status_code in (403, 429):
            raise DiscoveryError(f"YouTube Data API quota or access limit (HTTP {detail_response.status_code})")
        detail_response.raise_for_status()
        detail_data = detail_response.json()
    except DiscoveryError:
        raise
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise DiscoveryError(f"YouTube Data API request failed ({type(exc).__name__})") from exc

    return rank_video_details(
        detail_data.get("items", []),
        topic=topic,
        now=current_time,
        recent_days=recent_days,
    )
