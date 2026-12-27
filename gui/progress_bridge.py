"""Redirect CLI print/tqdm and pytubefix progress into GUI callbacks without editing CLI files."""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable

from core.errors import CancelledError

_tls = threading.local()


class _EmitStream:
    def __init__(self, emit: Callable[[str], None], fallback):
        self._emit = emit
        self._fallback = fallback

    def write(self, data: str) -> int:
        if not data:
            return 0
        text = data.replace("\r", "\n")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                try:
                    self._emit(stripped)
                except Exception:
                    pass
        try:
            self._fallback.write(data)
        except Exception:
            pass
        return len(data)

    def flush(self) -> None:
        try:
            self._fallback.flush()
        except Exception:
            pass

    def isatty(self) -> bool:
        return False


def current_cancel() -> threading.Event | None:
    return getattr(_tls, "cancel", None)


def current_pause() -> threading.Event | None:
    return getattr(_tls, "pause", None)


def current_progress() -> Callable | None:
    return getattr(_tls, "progress", None)


def emit_log(message: str) -> None:
    fn = getattr(_tls, "log", None)
    if fn:
        fn(str(message))


def bind_job(
    cancel: threading.Event,
    progress: Callable[[int, int, str], None],
    log: Callable[[str], None],
    pause: threading.Event | None = None,
):
    _tls.cancel = cancel
    _tls.pause = pause
    _tls.progress = progress
    _tls.log = log


def unbind_job():
    _tls.cancel = None
    _tls.pause = None
    _tls.progress = None
    _tls.log = None


def patched_on_progress(stream, chunk: bytes, bytes_remaining: int) -> None:
    cancel = current_cancel()
    if cancel is not None and cancel.is_set():
        raise CancelledError("Download cancelled")
    cb = current_progress()
    total = getattr(stream, "filesize", 0) or 0
    done = max(total - bytes_remaining, 0) if total else 0
    if cb:
        cb(done, total, f"{bytes_remaining / 1_000_000:.2f} MB left")


def patch_downloader_progress() -> None:
    from cli import downloader
    import time as _time

    downloader.on_progress = patched_on_progress

    def _init(video_stream, audio_stream):
        downloader.start_time = _time.time()

        class _Dummy:
            def update(self, *args, **kwargs):
                return None

            def set_postfix(self, *args, **kwargs):
                return None

            def close(self):
                return None

        downloader.pbar = _Dummy()

    downloader.initilise_progress_bar = _init
    downloader.start_time = time.time()


def redirect_stdio(emit: Callable[[str], None]):
    stdout, stderr = sys.stdout, sys.stderr
    sys.stdout = _EmitStream(emit, stdout)
    sys.stderr = _EmitStream(emit, stderr)
    return stdout, stderr


def restore_stdio(stdout, stderr) -> None:
    sys.stdout = stdout
    sys.stderr = stderr
