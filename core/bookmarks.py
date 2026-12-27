"""Persistent JSON bookmark storage (title + URL) for later downloads."""

from __future__ import annotations

import json
from pathlib import Path


def read_bookmarks(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("url", "")).strip()
        if not url or url in seen:
            continue
        seen.add(url)
        title = str(entry.get("title", "")).strip() or url
        items.append({"url": url, "title": title})
    return items


def write_bookmarks(path: Path, items: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def add_bookmarks(path: Path, new_items: list[dict]) -> tuple[int, list[dict]]:
    """Append bookmarks deduplicating by URL. Returns (added_count, updated_list)."""
    existing = read_bookmarks(path)
    by_url: dict[str, dict] = {item["url"]: item for item in existing}
    added = 0
    for entry in new_items:
        url = str(entry.get("url", "")).strip()
        if not url:
            continue
        title = str(entry.get("title", "")).strip() or url
        if url in by_url:
            # Upgrade placeholder URL-only title if a real title arrives later
            if by_url[url]["title"] == url and title != url:
                by_url[url]["title"] = title
            continue
        record = {"url": url, "title": title}
        existing.append(record)
        by_url[url] = record
        added += 1
    write_bookmarks(path, existing)
    return added, existing


def remove_bookmarks(path: Path, urls: list[str]) -> tuple[int, list[dict]]:
    """Remove bookmarks matching any URL in urls. Returns (removed_count, updated_list)."""
    targets = {str(u).strip() for u in urls if str(u).strip()}
    existing = read_bookmarks(path)
    kept = [item for item in existing if item["url"] not in targets]
    removed = len(existing) - len(kept)
    if removed:
        write_bookmarks(path, kept)
    return removed, kept


def clear_bookmarks(path: Path) -> None:
    write_bookmarks(path, [])
