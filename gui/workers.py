from __future__ import annotations

import logging
import threading
import traceback
from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from gui.progress_bridge import (
    CancelledError,
    bind_job,
    redirect_stdio,
    restore_stdio,
    unbind_job,
)
from core.errors import DragonError
from gui.services import GuiError, friendly_pytube_error

logger = logging.getLogger("dragon")


class WorkerSignals(QObject):
    log = Signal(str)
    # Use `object` instead of `int` so files larger than 2 GB (32-bit signed int max) never overflow
    progress = Signal(object, object, str)
    finished = Signal(object)
    failed = Signal(str)
    ended = Signal()


class Job(QRunnable):
    def __init__(self, fn: Callable, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.cancel_event = threading.Event()
        # Gate event: set = running, clear = paused
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.setAutoDelete(True)

    @property
    def paused(self) -> bool:
        return not self.pause_event.is_set()

    def pause(self) -> bool:
        if self.cancel_event.is_set() or not self.pause_event.is_set():
            return False
        self.pause_event.clear()
        return True

    def resume(self) -> bool:
        if self.cancel_event.is_set() or self.pause_event.is_set():
            return False
        self.pause_event.set()
        return True

    def cancel(self) -> bool:
        if self.cancel_event.is_set():
            return False
        self.cancel_event.set()
        # Wake up immediately if currently paused so cleanup runs without delay
        self.pause_event.set()
        return True

    @Slot()
    def run(self) -> None:
        def log(message: str) -> None:
            self.signals.log.emit(str(message))

        def progress(done: int, total: int, extra: str = "") -> None:
            self.signals.progress.emit(int(done), int(total), extra)

        bind_job(self.cancel_event, progress, log, pause=self.pause_event)
        stdout, stderr = redirect_stdio(log)
        try:
            if self.cancel_event.is_set():
                raise CancelledError("Cancelled")
            result = self.fn(*self.args, **self.kwargs)
            if self.cancel_event.is_set():
                raise CancelledError("Cancelled")
            self.signals.finished.emit(result)
        except CancelledError:
            self.signals.failed.emit("Cancelled.")
        except (GuiError, DragonError) as exc:
            if self.cancel_event.is_set():
                self.signals.failed.emit("Cancelled.")
            else:
                self.signals.failed.emit(str(exc))
        except Exception as exc:
            if self.cancel_event.is_set():
                self.signals.failed.emit("Cancelled.")
            else:
                from gui.settings_store import load_error_mode

                dev_mode = load_error_mode() == "developer"
                logger.error("Worker error\n%s", traceback.format_exc())
                self.signals.failed.emit(friendly_pytube_error(exc, dev_mode=dev_mode))
        finally:
            restore_stdio(stdout, stderr)
            unbind_job()
            self.signals.ended.emit()


class JobManager:
    def __init__(self):
        self.pool = QThreadPool.globalInstance()
        self._job: Job | None = None

    @property
    def busy(self) -> bool:
        return self._job is not None

    @property
    def paused(self) -> bool:
        return self._job is not None and self._job.paused

    def start(self, job: Job) -> None:
        self._job = job
        job.signals.ended.connect(lambda j=job: self.clear_job(j))
        self.pool.start(job)

    def pause(self) -> bool:
        if self._job is not None:
            return self._job.pause()
        return False

    def resume(self) -> bool:
        if self._job is not None:
            return self._job.resume()
        return False

    def cancel(self) -> bool:
        if self._job is not None:
            return self._job.cancel()
        return False

    def clear_job(self, job: Job) -> None:
        if self._job is job:
            self._job = None

    def _clear(self) -> None:
        self._job = None
