from __future__ import annotations

from pathlib import Path


def read_links(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip()
    ]


def write_links(path: Path, links: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text = "\n".join(links) + ("\n" if links else "")
    path.write_text(write_text, encoding="utf-8")


def append_links(path: Path, links: list[str]) -> None:
    existing = read_links(path)
    write_links(path, existing + [link.strip() for link in links if link.strip()])


def clear_links(path: Path) -> None:
    write_links(path, [])


def append_temp_link(path: Path, title: str, url: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as handle:
        handle.write(f"{title} --> {url}\n")
