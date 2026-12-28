import hashlib
import re

TITLE_UNSAFE = re.compile(r'[<>:"/\\|?*\']')
FILENAME_UNSAFE = re.compile(r"[^\w\s-]")
NON_ASCII_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")


def sanitize_title(title: str) -> str:
    return TITLE_UNSAFE.sub("", title or "").strip()


def sanitize_filename(name: str) -> str:
    return FILENAME_UNSAFE.sub("_", name or "").strip()


def compatible_filename(title: str, max_len: int = 60, fallback: str = "track") -> str:
    """Return a short ASCII-only filename safe for USB speakers and car stereos."""
    raw = (title or "").strip()
    cleaned = NON_ASCII_UNSAFE.sub("_", raw).strip("_-")
    cleaned = re.sub(r"_{2,}", "_", cleaned)
    if len(cleaned) < 2:
        digest = hashlib.md5(raw.encode("utf-8", errors="ignore")).hexdigest()[:6]
        return f"{fallback}_{digest}"
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip("_-")
    return cleaned or f"{fallback}_file"


def normalize_resolution(value: str, default: str = "720p") -> str:
    text = (value or "").strip().lower()
    if not text:
        return default
    if text.isdigit():
        text = f"{text}p"
    if not text.endswith("p"):
        text = f"{text}p"
    return text
