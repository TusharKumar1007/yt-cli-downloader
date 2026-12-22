import re

TITLE_UNSAFE = re.compile(r'[<>:"/\\|?*\']')
FILENAME_UNSAFE = re.compile(r"[^\w\s-]")


def sanitize_title(title: str) -> str:
    return TITLE_UNSAFE.sub("", title or "").strip()


def sanitize_filename(name: str) -> str:
    return FILENAME_UNSAFE.sub("_", name or "").strip()


def normalize_resolution(value: str, default: str = "720p") -> str:
    text = (value or "").strip().lower()
    if not text:
        return default
    if text.isdigit():
        text = f"{text}p"
    if not text.endswith("p"):
        text = f"{text}p"
    return text
