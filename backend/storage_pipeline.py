"""Storage upload adapters for generated video artifacts."""
import hashlib
import logging
import os
import re
import time
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from uuid import uuid4

import httpx

log = logging.getLogger("storage_pipeline")
STORAGE_TIMEOUT_SECONDS = 120
STORAGE_TIMEOUT = httpx.Timeout(STORAGE_TIMEOUT_SECONDS, connect=15)


class StorageError(Exception):
    """Raised when an upload provider is missing or returns an unusable URL."""


def cloudinary_credentials() -> tuple[str, str, str] | None:
    cloudinary_url = os.getenv("CLOUDINARY_URL", "").strip()
    if cloudinary_url:
        parsed = urlparse(cloudinary_url)
        if (
            parsed.scheme == "cloudinary"
            and parsed.hostname
            and parsed.username
            and parsed.password
        ):
            return parsed.hostname, unquote(parsed.username), unquote(parsed.password)

    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    api_key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()
    if cloud_name and api_key and api_secret:
        return cloud_name, api_key, api_secret
    return None


def is_cloudinary_configured() -> bool:
    return cloudinary_credentials() is not None


def is_legacy_upload_configured() -> bool:
    return bool(os.getenv("MEDIA_UPLOAD_URL", "").strip() and os.getenv("MEDIA_UPLOAD_API_KEY", "").strip())


def is_configured() -> bool:
    return is_cloudinary_configured() or is_legacy_upload_configured()


def _validate_https_url(value: object, *, require_mp4: bool) -> str:
    if not isinstance(value, str):
        raise StorageError("Upload provider did not return a media URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise StorageError("Upload provider must return a public HTTPS media URL")
    if require_mp4 and not parsed.path.lower().endswith(".mp4"):
        raise StorageError("Upload provider must return a direct HTTPS .mp4 URL")
    return value


class CloudinaryUploader:
    def upload(self, file_path: Path, title: str, *, dry_run: bool = False) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title).strip("-_").lower()[:60] or "short"
        public_id = f"{slug}-{uuid4().hex[:12]}"
        if dry_run:
            return f"https://dry-run.invalid/{public_id}.mp4"

        started = time.monotonic()
        log.info("media_stage stage=upload event=start provider=cloudinary timeout_seconds=%s", STORAGE_TIMEOUT_SECONDS)
        try:
            credentials = cloudinary_credentials()
            if not credentials:
                raise StorageError("Configure CLOUDINARY_URL or the CLOUDINARY_CLOUD_NAME/API_KEY/API_SECRET values")
            cloud_name, api_key, api_secret = credentials
            timestamp = str(int(time.time()))
            signed_values = {"public_id": public_id, "timestamp": timestamp}
            signature_base = "&".join(f"{key}={signed_values[key]}" for key in sorted(signed_values))
            signature = hashlib.sha1(f"{signature_base}{api_secret}".encode("utf-8")).hexdigest()
            endpoint = f"https://api.cloudinary.com/v1_1/{quote(cloud_name, safe='')}/video/upload"
            with file_path.open("rb") as media_file:
                response = httpx.post(
                    endpoint,
                    data={
                        "api_key": api_key,
                        "timestamp": timestamp,
                        "public_id": public_id,
                        "signature": signature,
                    },
                    files={"file": (file_path.name, media_file, "video/mp4")},
                    timeout=STORAGE_TIMEOUT,
                )
                response.raise_for_status()
                upload_result = response.json()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            log.error(
                "media_stage stage=upload event=failed provider=cloudinary error_type=%s",
                type(exc).__name__,
            )
            raise StorageError(f"Cloudinary upload failed ({type(exc).__name__})") from exc
        except StorageError as exc:
            log.error(
                "media_stage stage=upload event=failed provider=cloudinary error_type=%s",
                type(exc).__name__,
            )
            raise
        try:
            if not isinstance(upload_result, dict):
                raise StorageError("Cloudinary returned invalid upload data")
            media_url = _validate_https_url(upload_result.get("secure_url"), require_mp4=True)
        except StorageError as exc:
            log.error("media_stage stage=upload event=failed provider=cloudinary error_type=%s", type(exc).__name__)
            raise
        log.info(
            "media_stage stage=upload event=done provider=cloudinary duration_ms=%s",
            round((time.monotonic() - started) * 1000),
        )
        return media_url

    def upload_image(self, file_path: Path, title: str, *, dry_run: bool = False) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title).strip("-_").lower()[:60] or "image-post"
        public_id = f"{slug}-{uuid4().hex[:12]}"
        if dry_run:
            return f"https://dry-run.invalid/{public_id}.png"

        credentials = cloudinary_credentials()
        if not credentials:
            raise StorageError("Configure CLOUDINARY_URL or the CLOUDINARY_CLOUD_NAME/API_KEY/API_SECRET values")
        cloud_name, api_key, api_secret = credentials
        timestamp = str(int(time.time()))
        signed_values = {"public_id": public_id, "timestamp": timestamp}
        signature_base = "&".join(f"{key}={signed_values[key]}" for key in sorted(signed_values))
        signature = hashlib.sha1(f"{signature_base}{api_secret}".encode("utf-8")).hexdigest()
        endpoint = f"https://api.cloudinary.com/v1_1/{quote(cloud_name, safe='')}/image/upload"
        try:
            with file_path.open("rb") as media_file:
                response = httpx.post(
                    endpoint,
                    data={
                        "api_key": api_key,
                        "timestamp": timestamp,
                        "public_id": public_id,
                        "signature": signature,
                    },
                    files={"file": (file_path.name, media_file, "image/png")},
                    timeout=STORAGE_TIMEOUT,
                )
                response.raise_for_status()
                result = response.json()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            log.error("image_upload event=failed provider=cloudinary error_type=%s", type(exc).__name__)
            raise StorageError(f"Cloudinary image upload failed ({type(exc).__name__})") from exc
        if not isinstance(result, dict):
            raise StorageError("Cloudinary returned invalid image upload data")
        return _validate_https_url(result.get("secure_url"), require_mp4=False)


class LegacyHttpUploader:
    def upload(self, file_path: Path, title: str, *, dry_run: bool = False) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title).strip("-_").lower()[:60] or "short"
        if dry_run:
            return f"https://dry-run.invalid/{slug}.mp4"

        started = time.monotonic()
        log.info("media_stage stage=upload event=start provider=legacy timeout_seconds=%s", STORAGE_TIMEOUT_SECONDS)
        endpoint = os.getenv("MEDIA_UPLOAD_URL", "").strip()
        api_key = os.getenv("MEDIA_UPLOAD_API_KEY", "").strip()
        if not endpoint or not api_key:
            log.error("media_stage stage=upload event=failed provider=legacy error_type=ConfigurationError")
            raise StorageError("Configure MEDIA_UPLOAD_URL and MEDIA_UPLOAD_API_KEY")

        try:
            with file_path.open("rb") as media_file:
                response = httpx.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}"},
                    files={"file": (file_path.name, media_file, "video/mp4")},
                    data={"title": title, "content_type": "video/mp4"},
                    timeout=STORAGE_TIMEOUT,
                )
                response.raise_for_status()
                upload_result = response.json()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            log.error(
                "media_stage stage=upload event=failed provider=legacy error_type=%s",
                type(exc).__name__,
            )
            raise StorageError(f"Media upload failed ({type(exc).__name__})") from exc

        try:
            if not isinstance(upload_result, dict):
                raise StorageError("Media upload provider returned invalid data")
            media_url = _validate_https_url(
                upload_result.get("media_url") or upload_result.get("url"),
                require_mp4=False,
            )
        except StorageError as exc:
            log.error("media_stage stage=upload event=failed provider=legacy error_type=%s", type(exc).__name__)
            raise
        log.info(
            "media_stage stage=upload event=done provider=legacy duration_ms=%s",
            round((time.monotonic() - started) * 1000),
        )
        return media_url

    def upload_image(self, file_path: Path, title: str, *, dry_run: bool = False) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title).strip("-_").lower()[:60] or "image-post"
        if dry_run:
            return f"https://dry-run.invalid/{slug}.png"
        endpoint = os.getenv("MEDIA_UPLOAD_URL", "").strip()
        api_key = os.getenv("MEDIA_UPLOAD_API_KEY", "").strip()
        if not endpoint or not api_key:
            raise StorageError("Configure MEDIA_UPLOAD_URL and MEDIA_UPLOAD_API_KEY")
        try:
            with file_path.open("rb") as media_file:
                response = httpx.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}"},
                    files={"file": (file_path.name, media_file, "image/png")},
                    data={"title": title, "content_type": "image/png"},
                    timeout=STORAGE_TIMEOUT,
                )
                response.raise_for_status()
                result = response.json()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            log.error("image_upload event=failed provider=legacy error_type=%s", type(exc).__name__)
            raise StorageError(f"Image upload failed ({type(exc).__name__})") from exc
        if not isinstance(result, dict):
            raise StorageError("Media upload provider returned invalid image data")
        return _validate_https_url(result.get("media_url") or result.get("url"), require_mp4=False)


def get_uploader(*, dry_run: bool = False):
    if dry_run:
        return CloudinaryUploader()
    if is_cloudinary_configured():
        return CloudinaryUploader()
    if is_legacy_upload_configured():
        return LegacyHttpUploader()
    raise StorageError("Configure Cloudinary or the existing MEDIA_UPLOAD_URL adapter")
