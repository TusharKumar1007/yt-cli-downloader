from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from core.errors import CancelledError

logger = logging.getLogger("dragon")

ProgressCb = Callable[[int, int, str], None]
LogCb = Callable[[str], None]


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
    def _on_progress(stream, chunk: bytes, bytes_remaining: int) -> None:
        ctx.check()
        total = getattr(stream, "filesize", 0) or 0
        done = max(total - bytes_remaining, 0) if total else 0
        ctx.report(done, total, f"{bytes_remaining / 1_000_000:.2f} MB left")

    return _on_progress
