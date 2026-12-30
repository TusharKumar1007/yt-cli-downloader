import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.errors import CancelledError
from core.ffmpeg_ops import _run_ffmpeg
from core.playlist import _collect_scrolled_links, _unique_watch_urls, fetch_playlist_urls
from core.progress import JobContext, pytube_progress
from core.youtube import _save_audio, download_batch_videos, download_video_fast


class CancellationCoreTests(unittest.TestCase):
    def test_pytube_progress_raises_when_cancelled(self):
        cancel = threading.Event()
        cancel.set()
        cb = pytube_progress(JobContext(cancel=cancel))
        stream = MagicMock(filesize=1000)
        with self.assertRaises(CancelledError):
            cb(stream, b"x", 500)

    def test_unique_watch_urls_stops_mid_pagination(self):
        cancel = threading.Event()
        yielded = []

        def lazy_urls():
            for i in range(5):
                url = f"https://www.youtube.com/watch?v=abcdefghij{i}"
                yielded.append(url)
                if i == 1:
                    cancel.set()
                yield url

        with self.assertRaises(CancelledError):
            _unique_watch_urls(lazy_urls(), JobContext(cancel=cancel))
        # Stops right after item 1 triggered cancel, before pulling item 2
        self.assertEqual(len(yielded), 2)

    def test_fetch_playlist_urls_does_not_fallback_to_browser_on_cancel(self):
        cancel = threading.Event()

        def fake_pytubefix(url, ctx):
            cancel.set()
            ctx.check()

        with (
            patch("core.playlist._entries_from_pytubefix", side_effect=fake_pytubefix),
            patch("core.playlist._fetch_with_browser") as mock_browser,
        ):
            with self.assertRaises(CancelledError):
                fetch_playlist_urls(
                    "https://www.youtube.com/playlist?list=PL12345",
                    JobContext(cancel=cancel),
                )
            mock_browser.assert_not_called()

    def test_collect_scrolled_links_wakes_immediately_on_cancel(self):
        cancel = threading.Event()
        driver = MagicMock()
        driver.find_elements.return_value = []

        def set_cancel_soon():
            time.sleep(0.05)
            cancel.set()

        t = threading.Thread(target=set_cancel_soon, daemon=True)
        t.start()
        start = time.monotonic()
        with self.assertRaises(CancelledError):
            _collect_scrolled_links(driver, JobContext(cancel=cancel))
        elapsed = time.monotonic() - start
        t.join(timeout=1)
        self.assertLess(elapsed, 0.5)

    def test_batch_stops_immediately_when_cancelled_during_first_video(self):
        cancel = threading.Event()
        started = []

        def fake_download(url, res, out, temp_path, ctx):
            started.append(url)
            cancel.set()
            ctx.check()
            return "Title", 0

        urls = [
            "https://www.youtube.com/watch?v=11111111111",
            "https://www.youtube.com/watch?v=22222222222",
            "https://www.youtube.com/watch?v=33333333333",
        ]
        with patch("core.youtube.download_video_fast", side_effect=fake_download):
            with self.assertRaises(CancelledError):
                download_batch_videos(urls, "720p", ctx=JobContext(cancel=cancel))
        self.assertEqual(started, [urls[0]])

    def test_batch_stops_between_videos_preserving_completed(self):
        cancel = threading.Event()
        started = []
        with tempfile.TemporaryDirectory() as tmp:
            completed_file = Path(tmp) / "Video1z.mp4"

            def fake_download(url, res, out, temp_path, ctx):
                started.append(url)
                if len(started) == 1:
                    completed_file.write_bytes(b"done")
                    cancel.set()
                    return "Video1", 0
                return "Video2", 0

            urls = [
                "https://www.youtube.com/watch?v=11111111111",
                "https://www.youtube.com/watch?v=22222222222",
            ]
            with patch("core.youtube.download_video_fast", side_effect=fake_download):
                with self.assertRaises(CancelledError):
                    download_batch_videos(urls, "720p", output_dir=tmp, ctx=JobContext(cancel=cancel))

            self.assertEqual(started, [urls[0]])
            self.assertTrue(completed_file.is_file())
            self.assertEqual(completed_file.read_bytes(), b"done")

    def test_batch_does_not_retry_fallback_after_cancel(self):
        cancel = threading.Event()
        calls = []

        def fake_download(url, res, out, temp_path, ctx):
            calls.append((url, res))
            cancel.set()
            return "No title", 404

        with patch("core.youtube.download_video_fast", side_effect=fake_download):
            with self.assertRaises(CancelledError):
                download_batch_videos(
                    ["https://www.youtube.com/watch?v=11111111111"],
                    "1080p",
                    ctx=JobContext(cancel=cancel),
                )
        self.assertEqual(calls, [("https://www.youtube.com/watch?v=11111111111", "1080p")])

    def test_save_audio_cleans_temp_file_and_skips_ffmpeg_on_cancel(self):
        cancel = threading.Event()
        with tempfile.TemporaryDirectory() as tmp:
            existing_mp3 = Path(tmp) / "Previous.mp3"
            existing_mp3.write_bytes(b"previous-ok")

            class FakeStream:
                mime_type = "audio/mp4"

                def download(self, output_path, filename):
                    (Path(output_path) / filename).write_bytes(b"partial")
                    cancel.set()

            with patch("core.youtube._run_ffmpeg") as mock_ffmpeg:
                with self.assertRaises(CancelledError):
                    _save_audio(FakeStream(), tmp, "Track1", JobContext(cancel=cancel))
                mock_ffmpeg.assert_not_called()

            self.assertFalse((Path(tmp) / "Track1_temp.mp4").exists())
            self.assertTrue(existing_mp3.is_file())
            self.assertEqual(existing_mp3.read_bytes(), b"previous-ok")

    def test_download_video_fast_skips_mux_when_cancelled_after_audio(self):
        cancel = threading.Event()
        with tempfile.TemporaryDirectory() as tmp:
            class FakeStream:
                title = "Sample"
                filesize = 1024

                def __init__(self, trigger_cancel=False):
                    self.trigger_cancel = trigger_cancel

                def download(self, output_path, filename):
                    (Path(output_path) / filename).write_bytes(b"data")
                    if self.trigger_cancel:
                        cancel.set()

            fake_yt = MagicMock()
            video_chain = fake_yt.streams.filter.return_value
            video_chain.first.side_effect = [
                FakeStream(trigger_cancel=False),
                FakeStream(trigger_cancel=True),
            ]

            with (
                patch("core.youtube.YouTube", return_value=fake_yt),
                patch("core.youtube.combine_video_audio") as mock_combine,
            ):
                with self.assertRaises(CancelledError):
                    download_video_fast(
                        "https://www.youtube.com/watch?v=11111111111",
                        "720p",
                        output_dir=tmp,
                        temp_links_path=Path(tmp) / "temp.txt",
                        ctx=JobContext(cancel=cancel),
                    )
                mock_combine.assert_not_called()

    def test_run_ffmpeg_terminates_subprocess_and_removes_partial_output(self):
        cancel = threading.Event()
        with tempfile.TemporaryDirectory() as tmp:
            partial_out = Path(tmp) / "out.mp4"
            partial_out.write_bytes(b"incomplete")

            fake_stream = MagicMock()
            fake_stream.compile.return_value = [
                sys.executable,
                "-c",
                "import time; time.sleep(30)",
            ]

            def cancel_soon():
                time.sleep(0.15)
                cancel.set()

            t = threading.Thread(target=cancel_soon, daemon=True)
            t.start()
            start = time.monotonic()
            with self.assertRaises(CancelledError):
                _run_ffmpeg(
                    fake_stream,
                    cmd="unused",
                    ctx=JobContext(cancel=cancel),
                    output_path=str(partial_out),
                )
            elapsed = time.monotonic() - start
            t.join(timeout=2)
            self.assertLess(elapsed, 3.0)
            self.assertFalse(partial_out.exists())


class WorkerAndGuiCancellationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _wait_until(self, predicate, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if predicate():
                return True
            time.sleep(0.01)
        return False

    def test_job_cancel_idempotent_and_clear_job_guarded(self):
        from gui.workers import Job, JobManager

        mgr = JobManager()
        job1 = Job(lambda: 1)
        job2 = Job(lambda: 2)
        mgr._job = job2
        mgr.clear_job(job1)
        self.assertIs(mgr._job, job2)
        mgr.clear_job(job2)
        self.assertIsNone(mgr._job)

        self.assertTrue(job1.cancel())
        self.assertFalse(job1.cancel())

    def test_job_does_not_emit_finished_when_cancelled_just_as_fn_returns(self):
        from gui.workers import Job

        job = Job(lambda: (job.cancel(), "ok")[1])
        events = []
        job.signals.finished.connect(lambda r: events.append(("finished", r)))
        job.signals.failed.connect(lambda m: events.append(("failed", m)))
        job.signals.ended.connect(lambda: events.append(("ended", None)))
        job.run()
        self.app.processEvents()
        self.assertEqual(events, [("failed", "Cancelled."), ("ended", None)])

    def _make_window(self, tmp_dir: str):
        from gui.main_window import MainWindow

        tmp = Path(tmp_dir)
        out_dir = tmp / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        links = tmp / "ytlinks.txt"
        links.write_text("", encoding="utf-8")
        temp_log = tmp / "temp_links.txt"
        temp_log.write_text("", encoding="utf-8")
        self._patches = [
            patch("gui.main_window.last_output_dir", return_value=str(out_dir)),
            patch("gui.main_window.save_output_dir"),
            patch("gui.main_window.save_geometry"),
            patch("gui.main_window.load_geometry", return_value=None),
            patch("gui.main_window.temp_links_file", return_value=temp_log),
            patch("gui.main_window.bookmarks_file_gui", return_value=tmp / "bookmarks.json"),
            patch("gui.pages.last_links_file", return_value=str(links)),
            patch("gui.pages.save_links_file"),
        ]
        for p in self._patches:
            p.start()
        return MainWindow()

    def _stop_patches(self):
        for p in getattr(self, "_patches", []):
            p.stop()
        self._patches = []

    def test_main_window_playlist_cancel_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = self._make_window(tmp)
            try:
                window.playlist.url.setText("https://www.youtube.com/playlist?list=PLTEST")
                window.playlist.as_video.setChecked(True)

                first_started = threading.Event()
                release_first = threading.Event()
                calls = []

                def fake_fetch(url):
                    return [
                        "https://www.youtube.com/watch?v=aaaaaaaaaaa",
                        "https://www.youtube.com/watch?v=bbbbbbbbbbb",
                    ]

                def fake_batch(urls, res, out):
                    from gui.progress_bridge import current_cancel

                    cancel = current_cancel()
                    for u in urls:
                        if cancel and cancel.is_set():
                            raise CancelledError("Cancelled")
                        calls.append(u)
                        first_started.set()
                        if not release_first.is_set():
                            cancel.wait(5)
                            raise CancelledError("Cancelled")
                    return [{"title": "ok", "path": os.path.join(out, "okz.mp4")}]

                with (
                    patch("gui.main_window.fetch_playlist_urls", side_effect=fake_fetch),
                    patch("gui.main_window.download_batch_videos", side_effect=fake_batch),
                ):
                    window._download_playlist()
                    self.assertTrue(self._wait_until(first_started.is_set, timeout=3.0))
                    self.assertTrue(window.cancel_btn.isEnabled())
                    self.assertFalse(window.playlist.download_btn.isEnabled())

                    # Multiple clicks should be safe and emit Cancel requested only once
                    window._cancel()
                    window._cancel()
                    self.assertFalse(window.cancel_btn.isEnabled())

                    self.assertTrue(self._wait_until(lambda: not window.jobs.busy, timeout=3.0))
                    log_text = window.log.toPlainText()
                    self.assertEqual(log_text.count("Cancel requested…"), 1)
                    self.assertIn("Cancelled.", log_text)
                    self.assertNotIn("Download complete.", log_text)
                    self.assertNotIn("Done.", log_text)
                    self.assertEqual(calls, ["https://www.youtube.com/watch?v=aaaaaaaaaaa"])
                    self.assertTrue(window.playlist.download_btn.isEnabled())
                    self.assertFalse(window.cancel_btn.isEnabled())

                    # Now start a second playlist download and verify it completes normally
                    calls.clear()
                    release_first.set()
                    window._download_playlist()
                    self.assertTrue(self._wait_until(lambda: not window.jobs.busy, timeout=3.0))
                    self.assertEqual(
                        calls,
                        [
                            "https://www.youtube.com/watch?v=aaaaaaaaaaa",
                            "https://www.youtube.com/watch?v=bbbbbbbbbbb",
                        ],
                    )
                    self.assertIn("Download complete.", window.log.toPlainText())
                    self.assertTrue(window.playlist.download_btn.isEnabled())
            finally:
                window.close()
                self._stop_patches()

    def test_main_window_audio_playlist_cancel_stops_remaining(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = self._make_window(tmp)
            try:
                window.playlist.url.setText("https://www.youtube.com/playlist?list=PLAUDIO")
                window.playlist.as_audio.setChecked(True)
                calls = []

                def fake_fetch(url):
                    return [
                        "https://www.youtube.com/watch?v=11111111111",
                        "https://www.youtube.com/watch?v=22222222222",
                        "https://www.youtube.com/watch?v=33333333333",
                    ]

                def fake_audio(url, idx, use_default, out, **_kwargs):
                    calls.append(url)
                    window.jobs.cancel()
                    return {"title": "A1", "path": os.path.join(out, "A1.mp3")}

                with (
                    patch("gui.main_window.fetch_playlist_urls", side_effect=fake_fetch),
                    patch("gui.main_window.download_audio_choice", side_effect=fake_audio),
                ):
                    window._download_playlist()
                    self.assertTrue(self._wait_until(lambda: not window.jobs.busy, timeout=3.0))

                self.assertEqual(calls, ["https://www.youtube.com/watch?v=11111111111"])
                log_text = window.log.toPlainText()
                self.assertIn("Cancelled.", log_text)
                self.assertNotIn("Download complete.", log_text)
            finally:
                window.close()
                self._stop_patches()

    def test_pause_resume_and_cancel_while_paused(self):
        from core.progress import JobContext, pytube_progress
        from gui.workers import Job

        # 1. JobContext blocks while paused and resumes cleanly
        pause_ev = threading.Event()
        pause_ev.set()
        cancel_ev = threading.Event()
        ctx = JobContext(cancel=cancel_ev, pause=pause_ev)
        self.assertEqual(ctx.check(), 0.0)

        pause_ev.clear()
        resumed_waited = []

        def waiter():
            resumed_waited.append(ctx.check())

        t = threading.Thread(target=waiter, daemon=True)
        t.start()
        time.sleep(0.08)
        self.assertTrue(t.is_alive())
        pause_ev.set()
        t.join(timeout=1.0)
        self.assertFalse(t.is_alive())
        self.assertGreaterEqual(resumed_waited[0], 0.05)

        # 2. Job.cancel() unblocks a paused job immediately
        job = Job(lambda: None)
        self.assertTrue(job.pause())
        self.assertFalse(job.pause())
        self.assertTrue(job.paused)
        self.assertTrue(job.cancel())
        self.assertTrue(job.pause_event.is_set())

        # 3. Cancel while paused raises CancelledError inside JobContext.check()
        pause_ev2 = threading.Event()
        cancel_ev2 = threading.Event()
        ctx2 = JobContext(cancel=cancel_ev2, pause=pause_ev2)
        errors = []

        def cancel_waiter():
            try:
                ctx2.check()
            except CancelledError as exc:
                errors.append(exc)

        t2 = threading.Thread(target=cancel_waiter, daemon=True)
        t2.start()
        time.sleep(0.05)
        cancel_ev2.set()
        pause_ev2.set()
        t2.join(timeout=1.0)
        self.assertEqual(len(errors), 1)

        # 4. pytube_progress excludes paused duration from speed calculation
        reports = []
        cb = pytube_progress(JobContext(progress=lambda d, tot, e: reports.append(e)))
        fake_stream = MagicMock(filesize=10_000_000)
        with patch("core.progress.time.monotonic", side_effect=[100.0, 102.0]):
            cb(fake_stream, b"x", 10_000_000)
            cb(fake_stream, b"x", 6_000_000)
        self.assertIn("2.00 MB/s", reports[1])

    def test_main_window_pause_resume_button_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = self._make_window(tmp)
            try:
                self.assertFalse(window.pause_btn.isEnabled())
                self.assertEqual(window.pause_btn.text(), "Pause")

                started = threading.Event()
                release = threading.Event()

                def fake_task():
                    started.set()
                    release.wait(5)
                    return "ok"

                window._run(fake_task)
                self.assertTrue(self._wait_until(started.is_set, timeout=2.0))
                self.assertTrue(window.pause_btn.isEnabled())

                # Pause -> Resume
                window._toggle_pause()
                self.assertEqual(window.pause_btn.text(), "Resume")
                self.assertTrue(window.jobs.paused)

                # Resume -> Pause
                window._toggle_pause()
                self.assertEqual(window.pause_btn.text(), "Pause")
                self.assertFalse(window.jobs.paused)

                release.set()
                self.assertTrue(self._wait_until(lambda: not window.jobs.busy, timeout=2.0))
                self.assertFalse(window.pause_btn.isEnabled())
                self.assertEqual(window.pause_btn.text(), "Pause")
            finally:
                window.close()
                self._stop_patches()

    def test_is_network_drop_and_auto_pause_on_network_drop(self):
        from urllib.error import HTTPError, URLError

        from core.youtube import _is_network_drop, _pause_on_network_drop

        self.assertTrue(_is_network_drop(URLError("getaddrinfo failed")))
        self.assertTrue(_is_network_drop(TimeoutError("timed out")))
        self.assertTrue(_is_network_drop(ConnectionResetError("reset")))
        self.assertTrue(_is_network_drop(RuntimeError("network is unreachable")))
        self.assertFalse(_is_network_drop(HTTPError("https://x", 403, "Forbidden", {}, None)))
        self.assertFalse(_is_network_drop(ValueError("bad input")))

        # Without pause event, returns False (does not block)
        self.assertFalse(_pause_on_network_drop(JobContext(), "https://youtu.be/test"))

        # With pause event, pauses and blocks until resumed
        pause_ev = threading.Event()
        pause_ev.set()
        cancel_ev = threading.Event()
        logs = []
        ctx = JobContext(cancel=cancel_ev, pause=pause_ev, log=logs.append)
        result = []

        def waiter():
            result.append(_pause_on_network_drop(ctx, "https://youtu.be/test"))

        t = threading.Thread(target=waiter, daemon=True)
        t.start()
        deadline = time.monotonic() + 1.0
        while pause_ev.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertFalse(pause_ev.is_set())
        self.assertTrue(any("Paused — connection lost" in m for m in logs))
        pause_ev.set()
        t.join(timeout=1.0)
        self.assertEqual(result, [True])
        self.assertTrue(any("Resumed" in m for m in logs))

        # Cancelling while auto-paused raises CancelledError
        pause_ev2 = threading.Event()
        pause_ev2.set()
        cancel_ev2 = threading.Event()
        ctx2 = JobContext(cancel=cancel_ev2, pause=pause_ev2)
        errs = []

        def cancel_waiter():
            try:
                _pause_on_network_drop(ctx2, "https://youtu.be/test")
            except CancelledError as exc:
                errs.append(exc)

        t2 = threading.Thread(target=cancel_waiter, daemon=True)
        t2.start()
        deadline = time.monotonic() + 1.0
        while pause_ev2.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        cancel_ev2.set()
        pause_ev2.set()
        t2.join(timeout=1.0)
        self.assertEqual(len(errs), 1)

    def test_offline_resume_guard_and_green_back_online_toast(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = self._make_window(tmp)
            try:
                started = threading.Event()
                release = threading.Event()

                def fake_task():
                    started.set()
                    release.wait(5)
                    return "ok"

                window._run(fake_task)
                self.assertTrue(self._wait_until(started.is_set, timeout=2.0))

                # Pause and go offline
                window._toggle_pause()
                self.assertTrue(window.jobs.paused)
                window._set_online_state(False)
                self.assertFalse(window.offline_banner.isHidden())
                self.assertIn("#9e6a03", window._toast.styleSheet())

                # Clicking Resume while offline must NOT resume
                window._toggle_pause()
                self.assertTrue(window.jobs.paused)
                self.assertEqual(window.pause_btn.text(), "Resume")
                self.assertIn("offline", window.log.toPlainText().lower())

                # Reconnecting shows green "Back online" toast and allows Resume
                window._set_online_state(True)
                self.assertTrue(window.offline_banner.isHidden())
                self.assertIn("#238636", window._toast.styleSheet())
                self.assertIn("Back online", window._toast.text())

                window._toggle_pause()
                self.assertFalse(window.jobs.paused)
                self.assertEqual(window.pause_btn.text(), "Pause")

                release.set()
                self.assertTrue(self._wait_until(lambda: not window.jobs.busy, timeout=2.0))
            finally:
                window.close()
                self._stop_patches()

    def test_large_file_progress_no_overflow_and_throttled(self):
        from gui.workers import WorkerSignals

        # 16.4 GB (far exceeds 32-bit signed int max of 2,147,483,647)
        total = 17_221_615_288
        received = []
        sig = WorkerSignals()
        sig.progress.connect(lambda d, t, e: received.append((d, t, e)))
        sig.progress.emit(total // 2, total, "50%")
        self.app.processEvents()
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0], (total // 2, total, "50%"))

        # Rapid chunk callbacks within 0.08s are throttled; final chunk always emits
        emits = []
        cb = pytube_progress(JobContext(progress=lambda d, t, e: emits.append((d, t, e))))
        fake_stream = MagicMock(filesize=total)
        with patch("core.progress.time.monotonic", side_effect=[10.0, 10.01, 10.02, 10.10, 10.11]):
            cb(fake_stream, b"x", total - 1024)         # first chunk -> emits
            cb(fake_stream, b"x", total - 2048)         # 0.01s -> throttled
            cb(fake_stream, b"x", total - 3072)         # 0.02s -> throttled
            cb(fake_stream, b"x", total - 4096)         # 0.10s -> emits
            cb(fake_stream, b"x", 0)                    # done -> always emits
        self.assertEqual(len(emits), 3)
        self.assertEqual(emits[-1][0], total)


if __name__ == "__main__":
    unittest.main()
