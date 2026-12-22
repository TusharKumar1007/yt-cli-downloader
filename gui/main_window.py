from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from gui.bootstrap import (
    APP_NAME,
    APP_VERSION,
    default_output_dir,
    icon_path,
    temp_links_file,
)
from gui.pages import (
    AudioPage,
    BatchPage,
    ConvertPage,
    PlaylistPage,
    SettingsPage,
    SinglePage,
    ToolsPage,
    confirm_clear,
)
from core.errors import CancelledError
from gui.progress_bridge import current_cancel, emit_log
from gui.services import (
    combine_files,
    convert_mp4_to_mp3,
    download_audio_choice,
    download_batch_videos,
    download_hls,
    download_single_video,
    download_video_without_audio,
    fetch_playlist_urls,
    fetch_resolutions,
    list_audio_streams,
    open_file,
    read_links,
    uptune_mp3,
    write_links,
)
from gui.settings_store import (
    last_output_dir,
    load_geometry,
    load_theme,
    save_geometry,
    save_last_url,
    save_output_dir,
    save_theme,
)
from gui.theme import apply_theme
from gui.widgets import PathRow
from gui.workers import Job, JobManager

NAV = [
    "Single video",
    "Batch",
    "Playlist",
    "Audio",
    "Convert",
    "Tools",
    "Settings",
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        ico = icon_path()
        if ico.is_file():
            self.setWindowIcon(QIcon(str(ico)))
        self.jobs = JobManager()
        self._last_result_path: str | None = None
        self._theme = load_theme()

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(10)

        header = QHBoxLayout()
        self.output_row = PathRow("Output folder")
        self.output_row.set_path(last_output_dir())
        self.output_row.edit.setToolTip("Default is your Downloads folder, same as the CLI.")
        header.addWidget(self.output_row, stretch=1)
        outer.addLayout(header)

        split = QSplitter()
        self.nav = QListWidget()
        self.nav.setFixedWidth(180)
        for name in NAV:
            QListWidgetItem(name, self.nav)
        self.nav.setCurrentRow(0)
        split.addWidget(self.nav)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.single = SinglePage()
        self.batch = BatchPage()
        self.playlist = PlaylistPage()
        self.audio = AudioPage()
        self.convert = ConvertPage()
        self.tools = ToolsPage()
        self.settings_page = SettingsPage()
        for page in (
            self.single,
            self.batch,
            self.playlist,
            self.audio,
            self.convert,
            self.tools,
            self.settings_page,
        ):
            self.stack.addWidget(page)
        right_layout.addWidget(self.stack, stretch=3)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Live log")
        right_layout.addWidget(self.log, stretch=2)

        result_row = QHBoxLayout()
        self.result_label = QLabel("No result yet")
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        result_row.addWidget(self.result_label, stretch=1)
        self.copy_btn = QPushButton("Copy path")
        self.copy_btn.setObjectName("secondary")
        self.save_btn = QPushButton("Export log")
        self.save_btn.setObjectName("secondary")
        self.open_btn = QPushButton("Open file")
        self.open_btn.setObjectName("secondary")
        result_row.addWidget(self.copy_btn)
        result_row.addWidget(self.save_btn)
        result_row.addWidget(self.open_btn)
        right_layout.addLayout(result_row)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setEnabled(False)
        progress_row.addWidget(self.progress, stretch=1)
        progress_row.addWidget(self.cancel_btn)
        right_layout.addLayout(progress_row)

        split.addWidget(right)
        split.setStretchFactor(1, 1)
        outer.addWidget(split, stretch=1)

        status = QStatusBar()
        self.setStatusBar(status)
        status.showMessage("Ready")

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self._connect()
        self._load_batch_file()
        self._refresh_temp_log()
        self.settings_page.theme.setCurrentText(self._theme)
        geom = load_geometry()
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(1100, 760)

    def output_dir(self) -> str:
        path = self.output_row.path() or str(default_output_dir())
        Path(path).mkdir(parents=True, exist_ok=True)
        save_output_dir(path)
        return path

    def _connect(self) -> None:
        self.single.fetch_btn.clicked.connect(self._fetch_single_res)
        self.single.download_btn.clicked.connect(self._download_single)
        self.batch.load_btn.clicked.connect(self._load_batch_file)
        self.batch.save_btn.clicked.connect(self._save_batch_file)
        self.batch.clear_btn.clicked.connect(self._clear_batch_file)
        self.batch.download_btn.clicked.connect(self._download_batch)
        self.playlist.download_btn.clicked.connect(self._download_playlist)
        self.audio.fetch_btn.clicked.connect(self._fetch_audio)
        self.audio.download_btn.clicked.connect(self._download_audio)
        self.convert.convert_btn.clicked.connect(self._convert)
        self.tools.hls_btn.clicked.connect(self._hls)
        self.tools.fetch_silent_btn.clicked.connect(self._fetch_silent_res)
        self.tools.download_silent_btn.clicked.connect(self._download_silent)
        self.tools.combine_btn.clicked.connect(self._combine)
        self.tools.uptune_btn.clicked.connect(self._uptune)
        self.tools.refresh_log_btn.clicked.connect(self._refresh_temp_log)
        self.tools.copy_log_btn.clicked.connect(self._copy_temp_log)
        self.settings_page.theme.currentTextChanged.connect(self._change_theme)
        self.settings_page.help_btn.clicked.connect(self._about)
        self.cancel_btn.clicked.connect(self._cancel)
        self.copy_btn.clicked.connect(self._copy_result)
        self.save_btn.clicked.connect(self._export_log)
        self.open_btn.clicked.connect(self._open_result)

    def _append_log(self, text: str) -> None:
        self.log.appendPlainText(text)
        self.statusBar().showMessage(text[:120])

    def _task_buttons(self) -> list[QPushButton]:
        return [
            self.single.fetch_btn,
            self.single.download_btn,
            self.batch.download_btn,
            self.playlist.download_btn,
            self.audio.fetch_btn,
            self.audio.download_btn,
            self.convert.convert_btn,
            self.tools.hls_btn,
            self.tools.fetch_silent_btn,
            self.tools.download_silent_btn,
            self.tools.combine_btn,
            self.tools.uptune_btn,
        ]

    def _set_busy(self, busy: bool) -> None:
        self.cancel_btn.setEnabled(busy)
        for btn in self._task_buttons():
            btn.setEnabled(not busy)
        if busy:
            self.progress.setRange(0, 0)
            self.statusBar().showMessage("Working…")
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(0)

    def _run(self, fn, *args, on_ok=None) -> None:
        if self.jobs.busy:
            QMessageBox.information(self, APP_NAME, "A task is already running. Cancel it or wait.")
            return
        job = Job(fn, *args)
        was_cancelled = False

        def ok(result):
            if was_cancelled or job.cancel_event.is_set():
                return
            self._append_log("Done.")
            if on_ok:
                on_ok(result)

        def fail(message: str):
            nonlocal was_cancelled
            if message == "Cancelled." or job.cancel_event.is_set():
                was_cancelled = True
                self._append_log("Cancelled.")
                self.statusBar().showMessage("Cancelled.")
                return
            self._append_log(message)
            QMessageBox.warning(self, APP_NAME, message)

        def progress(done, total, extra):
            if was_cancelled or job.cancel_event.is_set():
                return
            if total > 0:
                self.progress.setRange(0, 100)
                self.progress.setValue(int(done * 100 / total))
            self.statusBar().showMessage(extra or "Downloading…")

        def on_ended(j=job):
            self.jobs.clear_job(j)
            if not self.jobs.busy:
                self._set_busy(False)
            if was_cancelled or j.cancel_event.is_set():
                self._refresh_temp_log()
                self.statusBar().showMessage("Cancelled.")

        job.signals.log.connect(self._append_log)
        job.signals.finished.connect(ok)
        job.signals.failed.connect(fail)
        job.signals.progress.connect(progress)
        job.signals.ended.connect(on_ended)
        self._set_busy(True)
        self._append_log("Starting…")
        self.jobs.start(job)

    def _cancel(self) -> None:
        if self.jobs.cancel():
            self.cancel_btn.setEnabled(False)
            self._append_log("Cancel requested…")
            self.statusBar().showMessage("Cancel requested…")

    def _show_result(self, path: str, title: str = "") -> None:
        self._last_result_path = path
        label = f"{title} — {path}" if title else path
        self.result_label.setText(label)
        self._refresh_temp_log()

    def _copy_result(self) -> None:
        text = self._last_result_path or self.result_label.text()
        QGuiApplication.clipboard().setText(text)

    def _export_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save log", str(Path.home() / "dragon-log.txt"), "Text (*.txt)")
        if path:
            Path(path).write_text(self.log.toPlainText(), encoding="utf-8")

    def _open_result(self) -> None:
        if self._last_result_path:
            try:
                open_file(self._last_result_path)
            except Exception as exc:
                QMessageBox.warning(self, APP_NAME, str(exc))

    def _change_theme(self, theme: str) -> None:
        app = QApplication.instance()
        apply_theme(app, theme)
        save_theme(theme)
        self._theme = theme

    def _about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {APP_VERSION}<br>"
            f"Author: Tushar Kumar<br><br>"
            "YouTube downloader desktop app. The original CLI (<code>python main.py</code>) is unchanged.<br><br>"
            "Need Chrome or Firefox for playlists. ffmpeg is bundled with the Windows build.",
        )

    def _fetch_single_res(self) -> None:
        url = self.single.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return
        save_last_url(url)

        def ok(items):
            self.single.resolutions.clear()
            self.single.resolutions.addItems(items)
            if not items:
                QMessageBox.warning(
                    self,
                    APP_NAME,
                    "This video might be recently uploaded. Try after 24 hours or use Blazing Fast.",
                )

        self._run(fetch_resolutions, url, self.single.blazing(), on_ok=ok)

    def _download_single(self) -> None:
        url = self.single.url.text().strip()
        res = self.single.resolutions.currentText().strip()
        if not url or not res:
            QMessageBox.warning(self, APP_NAME, "Enter a URL and fetch/select a resolution.")
            return
        save_last_url(url)
        blazing = self.single.blazing()
        play = self.single.open_after.isChecked()

        def ok(result):
            path = result.get("path", "")
            self._show_result(path, result.get("title", ""))
            if play and path:
                try:
                    open_file(path)
                except Exception as exc:
                    QMessageBox.warning(self, APP_NAME, f"Could not open the file. Try opening it manually.\n{exc}")

        self._run(download_single_video, url, res, blazing, self.output_dir(), on_ok=ok)

    def _load_batch_file(self) -> None:
        path = Path(self.batch.links_file.path() or "")
        self.batch.persist_path()
        self.batch.links_edit.setPlainText("\n".join(read_links(path)))

    def _save_batch_file(self) -> None:
        path = Path(self.batch.links_file.path() or "")
        if not path:
            QMessageBox.warning(self, APP_NAME, "Choose a links file path.")
            return
        write_links(path, self.batch.urls())
        self.batch.persist_path()
        self._append_log(f"Saved {path}")

    def _clear_batch_file(self) -> None:
        if not confirm_clear(self):
            self._append_log("Aborting clear. File data is preserved.")
            return
        path = Path(self.batch.links_file.path() or "")
        write_links(path, [])
        self.batch.links_edit.clear()
        self._append_log("File cleared successfully.")

    def _download_batch(self) -> None:
        urls = self.batch.urls()
        if not urls:
            QMessageBox.warning(self, APP_NAME, "Please add links (CLI option 5) before downloading.")
            return
        out = self.output_dir()
        if self.batch.as_video.isChecked():
            res = self.batch.resolution.currentText()
            def ok(results):
                if results:
                    self._show_result(results[-1]["path"], results[-1].get("title", ""))
                self._append_log(f"Finished {len(results)} video(s).")

            self._run(download_batch_videos, urls, res, out, on_ok=ok)
        else:
            use_default = self.batch.audio_default.isChecked()

            def run_audio_batch():
                cancel = current_cancel()
                results = []
                for index, url in enumerate(urls, start=1):
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                    emit_log(f"Downloading {index}/{len(urls)}")
                    results.append(download_audio_choice(url, None, use_default, out))
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                return results

            def ok(results):
                if results:
                    self._show_result(results[-1]["path"], results[-1].get("title", ""))

            self._run(run_audio_batch, on_ok=ok)

    def _download_playlist(self) -> None:
        url = self.playlist.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a public playlist URL.")
            return
        as_audio = self.playlist.as_audio.isChecked()
        res = self.playlist.resolution.currentText()
        out = self.output_dir()

        def run():
            cancel = current_cancel()

            def check_cancel():
                if cancel is not None and cancel.is_set():
                    raise CancelledError("Cancelled")

            check_cancel()
            links = fetch_playlist_urls(url)
            check_cancel()
            if as_audio:
                results = []
                for index, item in enumerate(links, start=1):
                    check_cancel()
                    emit_log(f"Downloading {index}/{len(links)}")
                    results.append(download_audio_choice(item, None, True, out))
                    check_cancel()
            else:
                results = download_batch_videos(links, res, out)
            check_cancel()
            return results

        def ok(results):
            self._append_log("Download complete.")
            if results:
                last = results[-1]
                self._show_result(last.get("path", ""), last.get("title", ""))

        self._run(run, on_ok=ok)

    def _fetch_audio(self) -> None:
        url = self.audio.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return

        def ok(payload):
            title, items = payload
            self.audio.qualities.clear()
            for item in items:
                self.audio.qualities.addItem(
                    f"{item['index']}. {item['abr']} - {item['mime']} - {item['codec']}",
                    item["index"],
                )
            self._append_log(f"Title: {title}")

        self._run(list_audio_streams, url, on_ok=ok)

    def _download_audio(self) -> None:
        url = self.audio.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return
        use_default = self.audio.use_default.isChecked()
        index = self.audio.qualities.currentData()
        if not use_default and index is None:
            QMessageBox.warning(self, APP_NAME, "Fetch qualities and pick one, or use the default 128kbps option.")
            return

        def ok(result):
            self._show_result(result["path"], result.get("title", ""))

        self._run(download_audio_choice, url, index, use_default, self.output_dir(), on_ok=ok)

    def _convert(self) -> None:
        src = self.convert.source.path()
        if not src:
            QMessageBox.warning(self, APP_NAME, "No file selected.")
            return
        high = bool(self.convert.mode.currentData())

        def ok(path):
            self._show_result(path)

        self._run(convert_mp4_to_mp3, src, self.convert.name.text(), high, self.output_dir(), on_ok=ok)

    def _hls(self) -> None:
        url = self.tools.hls_url.text().strip()
        name = self.tools.hls_name.text().strip()
        if not url or not name:
            QMessageBox.warning(self, APP_NAME, "Enter the .m3u8 URL and a file name.")
            return
        self._run(download_hls, url, name, self.output_dir(), on_ok=lambda p: self._show_result(p))

    def _fetch_silent_res(self) -> None:
        url = self.tools.yt_silent_url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return

        def ok(items):
            self.tools.silent_res.clear()
            self.tools.silent_res.addItems(items)
            if not items:
                QMessageBox.warning(
                    self,
                    APP_NAME,
                    "This video might be recently uploaded. Try after 24 hours or use Blazing Fast.",
                )

        self._run(fetch_resolutions, url, False, on_ok=ok)

    def _download_silent(self) -> None:
        url = self.tools.yt_silent_url.text().strip()
        res = self.tools.silent_res.currentText().strip()
        if not url or not res:
            QMessageBox.warning(self, APP_NAME, "Enter a URL and select a resolution.")
            return

        def ok(result):
            path = result["path"]
            self.tools.video_file.set_path(path)
            self._show_result(path, result.get("title", ""))

        self._run(download_video_without_audio, url, res, self.output_dir(), on_ok=ok)

    def _combine(self) -> None:
        video = self.tools.video_file.path()
        audio = self.tools.audio_file.path()
        if not video or not audio:
            QMessageBox.warning(self, APP_NAME, "Select video and audio files.")
            return
        self._run(combine_files, video, audio, self.output_dir(), on_ok=lambda p: self._show_result(p))

    def _uptune(self) -> None:
        src = self.tools.uptune_file.path()
        if not src:
            QMessageBox.warning(self, APP_NAME, "Please select a file.")
            return
        self._run(uptune_mp3, src, self.output_dir(), on_ok=lambda p: self._show_result(p))

    def _refresh_temp_log(self) -> None:
        path = temp_links_file()
        if path.is_file():
            self.tools.temp_log.setPlainText(path.read_text(encoding="utf-8", errors="replace"))
        else:
            self.tools.temp_log.setPlainText("")

    def _copy_temp_log(self) -> None:
        QGuiApplication.clipboard().setText(self.tools.temp_log.toPlainText())

    def closeEvent(self, event) -> None:
        save_geometry(self.saveGeometry())
        save_output_dir(self.output_dir())
        super().closeEvent(event)


def run() -> int:
    app = QApplication.instance() or QApplication([])
    apply_theme(app, load_theme())
    ico = icon_path()
    if ico.is_file():
        app.setWindowIcon(QIcon(str(ico)))
    window = MainWindow()
    window.show()
    return app.exec()
