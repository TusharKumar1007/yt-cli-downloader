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
        pause: threading.Event | None = None,
    ):
        self.progress = progress
        self.log = log
        self.cancel = cancel
        # Gate semantics: set = running, clear = paused (zero overhead when running)
        self.pause = pause

    def emit(self, message: str) -> None:
        logger.info(message)
        if self.log:
            self.log(message)

    def report(self, done: int, total: int, extra: str = "") -> None:
        if self.progress:
            self.progress(done, total, extra)

    def check(self) -> float:
        """Check cancellation and block while paused. Returns seconds spent paused."""
        if self.cancel is not None and self.cancel.is_set():
            raise CancelledError("Cancelled")
        paused_secs = 0.0
        if self.pause is not None and not self.pause.is_set():
            t0 = time.monotonic()
            while not self.pause.wait(0.1):
                if self.cancel is not None and self.cancel.is_set():
                    raise CancelledError("Cancelled")
            paused_secs = time.monotonic() - t0
            if self.cancel is not None and self.cancel.is_set():
                raise CancelledError("Cancelled")
        return paused_secs


def pytube_progress(ctx: JobContext):
    state: dict[str, float | int | None] = {
        "start": None,
        "stream_id": None,
        "paused": 0.0,
        "last_emit": 0.0,
    }

    def _on_progress(stream, chunk: bytes, bytes_remaining: int) -> None:
        waited = ctx.check()
        total = getattr(stream, "filesize", 0) or 0
        done = max(total - bytes_remaining, 0) if total else 0
        now = time.monotonic()
        stream_key = id(stream)
        is_new_stream = state["stream_id"] != stream_key or state["start"] is None
        if is_new_stream:
            state["stream_id"] = stream_key
            state["start"] = now
            state["paused"] = 0.0
            state["last_emit"] = 0.0
        elif waited:
            state["paused"] = float(state["paused"] or 0.0) + waited

        # Throttle cross-thread UI updates (~12 fps) so large 4K files never freeze Qt
        is_done = bytes_remaining <= 0 or (total > 0 and done >= total)
        last_emit = float(state["last_emit"] or 0.0)
        if not is_new_stream and not is_done and not waited and (now - last_emit) < 0.08:
            return
        state["last_emit"] = now

        elapsed = (now - float(state["start"])) - float(state["paused"] or 0.0)
        parts = [f"{bytes_remaining / (1024 * 1024):.2f} MB left"]
        if elapsed >= 0.25 and done > 0:
            speed = done / elapsed
            if speed > 0:
                parts.insert(0, _format_speed(speed))
                if bytes_remaining > 0:
                    parts[-1] = _format_eta(bytes_remaining / speed)
        ctx.report(done, total, " • ".join(parts))

    return _on_progress
