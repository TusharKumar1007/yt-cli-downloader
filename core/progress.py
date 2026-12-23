from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from core.errors import CancelledError

logger = logging.getLogger("dragon")

ProgressCb = Callable[[int, int, str], None]
LogCb = Callable[[str], None]


def _format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec >= 1_000_000:
        return f"{bytes_per_sec / 1_000_000:.2f} MB/s"
    if bytes_per_sec >= 1_000:
        return f"{bytes_per_sec / 1_000:.0f} KB/s"
    return f"{bytes_per_sec:.0f} B/s"


def _format_eta(seconds: float) -> str:
    secs = max(0, int(round(seconds)))
    if secs >= 3600:
        h, rem = divmod(secs, 3600)
        m, s = divmod(rem, 60)
        return f"{h}h {m}m left"
    if secs >= 60:
        m, s = divmod(secs, 60)
        return f"{m}m {s}s left"
    return f"{secs}s left"


class JobContext:
    def __init__(
        self,
        progress: ProgressCb | None = None,
        log: LogCb | None = None,
        cancel: threading.Event | None = None,
    ):
        self.progress = progress
        self.log = log
        self.cancel = cancel

    def emit(self, message: str) -> None:
        logger.info(message)
        if self.log:
            self.log(message)

    def report(self, done: int, total: int, extra: str = "") -> None:
        if self.progress:
            self.progress(done, total, extra)

    def check(self) -> None:
        if self.cancel is not None and self.cancel.is_set():
            raise CancelledError("Cancelled")


def pytube_progress(ctx: JobContext):
    state: dict[str, float | int | None] = {"start": None, "stream_id": None}

    def _on_progress(stream, chunk: bytes, bytes_remaining: int) -> None:
        ctx.check()
        total = getattr(stream, "filesize", 0) or 0
        done = max(total - bytes_remaining, 0) if total else 0
        now = time.monotonic()
        stream_key = id(stream)
        if state["stream_id"] != stream_key or state["start"] is None:
            state["stream_id"] = stream_key
            state["start"] = now
        elapsed = now - float(state["start"])
        parts = [f"{bytes_remaining / 1_000_000:.2f} MB left"]
        if elapsed >= 0.25 and done > 0:
            speed = done / elapsed
            if speed > 0:
                parts.insert(0, _format_speed(speed))
                if bytes_remaining > 0:
                    parts[-1] = _format_eta(bytes_remaining / speed)
        ctx.report(done, total, " • ".join(parts))

    return _on_progress
