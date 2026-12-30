from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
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
    logo_png_path,
    temp_links_file,
)
from gui.icons import svg_icon
from gui.pages import (
    AudioPage,
    BatchPage,
    BookmarksPage,
    ConvertPage,
    PlaylistPage,
    SettingsPage,
    SinglePage,
    ToolsPage,
    confirm_clear,
)
from core.bookmarks import add_bookmarks, clear_bookmarks, read_bookmarks, remove_bookmarks
from core.errors import CancelledError
from core.paths import bookmarks_file_gui
from gui.progress_bridge import current_cancel, emit_log
from gui.services import (
    combine_files,
    convert_mp4_to_mp3,
    download_audio_choice,
    download_batch_videos,
    download_hls,
    download_single_video,
    download_video_without_audio,
    fetch_playlist_entries,
    fetch_playlist_urls,
    fetch_resolutions,
    fetch_resolutions_with_preview,
    list_audio_streams,
    list_audio_streams_with_preview,
    open_file,
    read_links,
    uptune_mp3,
    write_links,
)
from gui.settings_store import (
    last_output_dir,
    load_compatible_filenames,
    load_error_mode,
    load_geometry,
    load_theme,
    save_compatible_filenames,
    save_error_mode,
    save_geometry,
    save_last_url,
    save_output_dir,
    save_theme,
)
from gui.theme import apply_theme
from gui.widgets import PathRow
from gui.workers import Job, JobManager

NAV_ICONS = [
    "single",
    "batch",
    "playlist",
    "bookmark",
    "audio",
    "convert",
    "tools",
    "settings",
]

NAV = [
    "Single video",
    "Batch",
    "Playlist",
    "Bookmarks",
    "Audio",
    "Convert",
    "Tools",
    "Settings",
]


class MainWindow(QMainWindow):
    connectivity_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        ico = icon_path()
        if ico.is_file():
            self.setWindowIcon(QIcon(str(ico)))
        self.jobs = JobManager()
        self._last_result_path: str | None = None
        self._theme = load_theme()
        self._error_mode = load_error_mode()
        self._compatible_names = load_compatible_filenames()

        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(196)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(8, 14, 8, 10)
        side_layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 0, 8, 6)
        brand_row.setSpacing(8)
        png = logo_png_path()
        icon_lbl = QLabel()
        if png.is_file():
            pix = QPixmap(str(png)).scaled(
                32,
                32,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            icon_lbl.setPixmap(pix)
            brand_row.addWidget(icon_lbl)
        elif ico.is_file():
            icon_lbl.setPixmap(QIcon(str(ico)).pixmap(32, 32))
            brand_row.addWidget(icon_lbl)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_title = QLabel(APP_NAME)
        brand_title.setObjectName("brandTitle")
        brand_ver = QLabel(f"v{APP_VERSION}")
        brand_ver.setObjectName("brandVersion")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_ver)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        side_layout.addLayout(brand_row)

        self.nav = QListWidget()
        self.nav.setObjectName("navList")
        self.nav.setIconSize(QSize(18, 18))
        for name in NAV:
            QListWidgetItem(name, self.nav)
        self.nav.setCurrentRow(0)
        side_layout.addWidget(self.nav, stretch=1)
        outer.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 14, 16, 12)
        content_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.output_row = PathRow("Output folder")
        self.output_row.set_path(last_output_dir())
        self.output_row.edit.setToolTip("Folder where downloaded videos and audio files are saved")
        self.open_folder_btn = QPushButton("Open folder")
        self.open_folder_btn.setObjectName("secondary")
        self.open_folder_btn.setToolTip("Open the output folder in File Explorer")
        header.addWidget(self.output_row, stretch=1)
        header.addWidget(self.open_folder_btn)
        content_layout.addLayout(header)

        # Offline status banner (hidden when online)
        self.offline_banner = QLabel("You are offline — check your internet connection to fetch or download.")
        self.offline_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.offline_banner.setStyleSheet(
            "background: #9e6a03; color: #ffffff; font-weight: 600; font-size: 9.5pt;"
            "border-radius: 8px; padding: 6px 12px;"
        )
        self.offline_banner.setVisible(False)
        content_layout.addWidget(self.offline_banner)

        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(6)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.stack.setMinimumHeight(180)
        self.single = SinglePage()
        self.batch = BatchPage()
        self.playlist = PlaylistPage()
        self.bookmarks = BookmarksPage()
        self.audio = AudioPage()
        self.convert = ConvertPage()
        self.tools = ToolsPage()
        self.settings_page = SettingsPage()
        for page in (
            self.single,
            self.batch,
            self.playlist,
            self.bookmarks,
            self.audio,
            self.convert,
            self.tools,
            self.settings_page,
        ):
            self.stack.addWidget(page)
        self.split.addWidget(self.stack)

        self.log_wrap = QWidget()
        self.log_wrap.setMinimumHeight(95)
        log_layout = QVBoxLayout(self.log_wrap)
        log_layout.setContentsMargins(0, 4, 0, 0)
        log_layout.setSpacing(4)
        log_bar = QHBoxLayout()
        log_title = QLabel("Activity log")
        log_title.setProperty("role", "hint")
        self.clear_log_btn = QPushButton("Clear")
        self.clear_log_btn.setObjectName("secondary")
        self.save_btn = QPushButton("Export log")
        self.save_btn.setObjectName("secondary")
        log_bar.addWidget(log_title)
        log_bar.addStretch()
        log_bar.addWidget(self.clear_log_btn)
        log_bar.addWidget(self.save_btn)
        log_layout.addLayout(log_bar)

        self.log = QPlainTextEdit()
        self.log.setObjectName("logView")
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Activity and download status messages appear here")
        self.log.setMinimumHeight(56)
        log_layout.addWidget(self.log, stretch=1)
        self.log_wrap.setVisible(False)
        self.split.addWidget(self.log_wrap)
        self.split.setStretchFactor(0, 5)
        self.split.setStretchFactor(1, 1)
        content_layout.addWidget(self.split, stretch=1)

        footer = QFrame()
        footer.setObjectName("footerCard")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.setSpacing(8)

        result_row = QHBoxLayout()
        result_row.setSpacing(8)
        self.result_label = QLabel("No completed download yet")
        self.result_label.setProperty("role", "result")
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        result_row.addWidget(self.result_label, stretch=1)
        self.toggle_log_btn = QPushButton("Show log")
        self.toggle_log_btn.setObjectName("secondary")
        self.toggle_log_btn.setToolTip("Show or hide the detailed activity log")
        self.copy_btn = QPushButton("Copy path")
        self.copy_btn.setObjectName("secondary")
        self.copy_btn.setEnabled(False)
        self.open_btn = QPushButton("Open file")
        self.open_btn.setObjectName("secondary")
        self.open_btn.setEnabled(False)
        result_row.addWidget(self.toggle_log_btn)
        result_row.addWidget(self.copy_btn)
        result_row.addWidget(self.open_btn)
        footer_layout.addLayout(result_row)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(8)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setObjectName("secondary")
        self.pause_btn.setEnabled(False)
        self.pause_btn.setToolTip("Pause or resume the current download")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setEnabled(False)
        progress_row.addWidget(self.progress, stretch=1)
        progress_row.addWidget(self.pause_btn)
        progress_row.addWidget(self.cancel_btn)
        footer_layout.addLayout(progress_row)

        content_layout.addWidget(footer)
        outer.addWidget(content, stretch=1)

        status = QStatusBar()
        self.setStatusBar(status)
        status.showMessage("Ready")

        self.setMinimumSize(940, 660)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self._connect()
        self._load_batch_file()
        self._refresh_bookmarks()
        self._refresh_temp_log()
        self._apply_icons(self._theme)
        self._is_online = True
        self.connectivity_changed.connect(self._set_online_state)
        self._net_timer = QTimer(self)
        self._net_timer.setInterval(5000)
        self._net_timer.timeout.connect(self._probe_connectivity_async)
        self._net_timer.start()
        self._probe_connectivity_async()
        self.settings_page.theme.setCurrentText(self._theme)
        mode_idx = self.settings_page.error_mode.findData(self._error_mode)
        self.settings_page.error_mode.setCurrentIndex(mode_idx if mode_idx >= 0 else 0)
        self.settings_page.compatible_names.setChecked(self._compatible_names)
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
        self.single.bookmark_btn.clicked.connect(self._bookmark_single)
        self.single.url.returnPressed.connect(self._fetch_single_res)
        self.batch.load_btn.clicked.connect(self._load_batch_file)
        self.batch.save_btn.clicked.connect(self._save_batch_file)
        self.batch.clear_btn.clicked.connect(self._clear_batch_file)
        self.batch.download_btn.clicked.connect(self._download_batch)
        self.playlist.fetch_btn.clicked.connect(self._fetch_playlist)
        self.playlist.download_btn.clicked.connect(self._download_playlist)
        self.playlist.bookmark_btn.clicked.connect(self._bookmark_playlist_selected)
        self.playlist.url.returnPressed.connect(self._fetch_playlist)
        self.bookmarks.download_selected_btn.clicked.connect(lambda: self._download_bookmarks(True))
        self.bookmarks.download_all_btn.clicked.connect(lambda: self._download_bookmarks(False))
        self.bookmarks.remove_selected_btn.clicked.connect(lambda: self._remove_bookmarks(True))
        self.bookmarks.remove_all_btn.clicked.connect(lambda: self._remove_bookmarks(False))
        self.audio.fetch_btn.clicked.connect(self._fetch_audio)
        self.audio.download_btn.clicked.connect(self._download_audio)
        self.audio.url.returnPressed.connect(self._fetch_audio)
        self.convert.convert_btn.clicked.connect(self._convert)
        self.tools.hls_btn.clicked.connect(self._hls)
        self.tools.fetch_silent_btn.clicked.connect(self._fetch_silent_res)
        self.tools.download_silent_btn.clicked.connect(self._download_silent)
        self.tools.yt_silent_url.returnPressed.connect(self._fetch_silent_res)
        self.tools.combine_btn.clicked.connect(self._combine)
        self.tools.uptune_btn.clicked.connect(self._uptune)
        self.tools.refresh_log_btn.clicked.connect(self._refresh_temp_log)
        self.tools.copy_log_btn.clicked.connect(self._copy_temp_log)
        self.settings_page.theme.currentTextChanged.connect(self._change_theme)
        self.settings_page.error_mode.currentIndexChanged.connect(self._change_error_mode)
        self.settings_page.compatible_names.toggled.connect(self._change_compatible_names)
        self.settings_page.help_btn.clicked.connect(self._about)
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.cancel_btn.clicked.connect(self._cancel)
        self.open_folder_btn.clicked.connect(self._open_output_folder)
        self.copy_btn.clicked.connect(self._copy_result)
        self.clear_log_btn.clicked.connect(self.log.clear)
        self.toggle_log_btn.clicked.connect(self._toggle_log)
        self.save_btn.clicked.connect(self._export_log)
        self.open_btn.clicked.connect(self._open_result)

    def _format_log_for_mode(self, text: str) -> str | None:
        if self._error_mode == "developer":
            return text
        if text.startswith("Client ") and "Retrying with " in text:
            return None
        if text.startswith("Skipped ") and " (" in text and not text.endswith("(no suitable stream found)."):
            prefix = text.split(" (", 1)[0]
            return f"{prefix} (skipped — video unavailable or failed)."
        return text

    def _append_log(self, text: str) -> None:
        display = self._format_log_for_mode(text)
        if display is None:
            return
        self.log.appendPlainText(display)
        self.statusBar().showMessage(display[:120])
        if display.startswith("Paused"):
            self._update_pause_button(True)
        elif display.startswith("Resumed"):
            self._update_pause_button(False)
        if display.startswith(("Downloading ", "Merging ", "Converting ", "Re-encoding ", "Reading playlist")):
            self.result_label.setText(display)

    def _task_buttons(self) -> list[QPushButton]:
        return [
            self.single.fetch_btn,
            self.single.download_btn,
            self.batch.download_btn,
            self.playlist.fetch_btn,
            self.playlist.download_btn,
            self.bookmarks.download_selected_btn,
            self.bookmarks.download_all_btn,
            self.audio.fetch_btn,
            self.audio.download_btn,
            self.convert.convert_btn,
            self.tools.hls_btn,
            self.tools.fetch_silent_btn,
            self.tools.download_silent_btn,
            self.tools.combine_btn,
            self.tools.uptune_btn,
        ]

    def _set_busy(self, busy: bool, keep_progress: bool = False) -> None:
        self.pause_btn.setEnabled(busy)
        self.cancel_btn.setEnabled(busy)
        self._update_pause_button(False)
        for btn in self._task_buttons():
            btn.setEnabled(not busy)
        if busy:
            self.progress.setValue(0)
            self.progress.setRange(0, 0)
            self.statusBar().showMessage("Working…")
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(100 if keep_progress else 0)

    def _update_pause_button(self, is_paused: bool) -> None:
        sec_color = "#24292f" if self._theme == "light" else "#c9d1d9"
        if is_paused:
            self.pause_btn.setText("Resume")
            self.pause_btn.setIcon(svg_icon("open", sec_color, 13))
        else:
            self.pause_btn.setText("Pause")
            self.pause_btn.setIcon(svg_icon("pause", sec_color, 13))

    def _toggle_pause(self) -> None:
        if not self.jobs.busy:
            return
        if self.jobs.paused:
            if not getattr(self, "_is_online", True):
                self._show_toast("You're offline — reconnect first, then click Resume", "warn")
                self._append_log("Cannot resume while offline — reconnect to the internet first.")
                self.statusBar().showMessage("Offline — reconnect to resume.")
                return
            if self.jobs.resume():
                self._update_pause_button(False)
                self._append_log("Resumed.")
                self.statusBar().showMessage("Resuming…")
        else:
            if self.jobs.pause():
                self._update_pause_button(True)
                self._append_log("Paused.")
                self.statusBar().showMessage("Paused.")

    def _run(self, fn, *args, on_ok=None) -> None:
        if self.jobs.busy:
            QMessageBox.information(self, APP_NAME, "A task is already running. Cancel it or wait.")
            return
        job = Job(fn, *args)
        was_cancelled = False
        succeeded = False

        def ok(result):
            nonlocal succeeded
            if was_cancelled or job.cancel_event.is_set():
                return
            succeeded = True
            self._append_log("Done.")
            if on_ok:
                on_ok(result)

        def fail(message: str):
            nonlocal was_cancelled
            if message == "Cancelled." or job.cancel_event.is_set():
                was_cancelled = True
                self._append_log("Cancelled.")
                self.statusBar().showMessage("Cancelled.")
                if not self._last_result_path:
                    self.result_label.setText("Cancelled.")
                return
            self._append_log(message)
            QMessageBox.warning(self, APP_NAME, message)

        def progress(done, total, extra):
            if was_cancelled or job.cancel_event.is_set() or job.paused:
                return
            if total > 0:
                if self.progress.maximum() != 100:
                    self.progress.setRange(0, 100)
                pct = max(0, min(100, int(done * 100 / total)))
                if self.progress.value() != pct:
                    self.progress.setValue(pct)
            self.statusBar().showMessage(extra or "Downloading…")

        def on_ended(j=job):
            self.jobs.clear_job(j)
            cancelled = was_cancelled or j.cancel_event.is_set()
            if not self.jobs.busy:
                self._set_busy(False, keep_progress=(succeeded and not cancelled))
            if cancelled:
                self._refresh_temp_log()
                self.statusBar().showMessage("Cancelled.")
            elif succeeded:
                self.statusBar().showMessage("Complete.")
            else:
                self.statusBar().showMessage("Ready")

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
            self.pause_btn.setEnabled(False)
            self.cancel_btn.setEnabled(False)
            self._append_log("Cancel requested…")
            self.statusBar().showMessage("Cancel requested…")

    def _show_result(self, path: str, title: str = "") -> None:
        self._last_result_path = path or None
        label = f"{title} — {path}" if title else (path or "No completed download yet")
        self.result_label.setText(label)
        has_path = bool(self._last_result_path)
        self.copy_btn.setEnabled(has_path)
        self.open_btn.setEnabled(has_path and Path(self._last_result_path).is_file())
        self._refresh_temp_log()

    def _toggle_log(self) -> None:
        visible = self.log_wrap.isHidden()
        self.log_wrap.setVisible(visible)
        self.toggle_log_btn.setText("Hide log" if visible else "Show log")
        if visible:
            total = max(self.split.height(), 480)
            log_h = min(200, max(140, total // 3))
            self.split.setSizes([total - log_h, log_h])

    def _open_output_folder(self) -> None:
        import os
        import platform
        import subprocess

        folder = self.output_row.path() or str(default_output_dir())
        if not Path(folder).is_dir():
            QMessageBox.warning(self, APP_NAME, f"Output folder does not exist:\n{folder}")
            return
        try:
            if platform.system() == "Windows":
                os.startfile(folder)  # type: ignore[attr-defined]
            elif platform.system() == "Linux":
                subprocess.run(["xdg-open", folder], check=False)
            else:
                subprocess.run(["open", folder], check=False)
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))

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

    def _apply_icons(self, theme: str) -> None:
        nav_color = "#4b5563" if theme == "light" else "#b1bac4"
        sec_color = "#24292f" if theme == "light" else "#c9d1d9"
        for i, icon_name in enumerate(NAV_ICONS):
            item = self.nav.item(i)
            if item is not None:
                item.setIcon(svg_icon(icon_name, nav_color, 18))
        # Action buttons (white on primary/success/danger, tinted on secondary)
        self.open_folder_btn.setIcon(svg_icon("folder", sec_color, 16))
        self.copy_btn.setIcon(svg_icon("copy", sec_color, 16))
        self.open_btn.setIcon(svg_icon("open", sec_color, 14))
        self._update_pause_button(self.jobs.paused)
        self.cancel_btn.setIcon(svg_icon("cancel", "#ffffff", 16))
        self.clear_log_btn.setIcon(svg_icon("trash", sec_color, 15))
        self.save_btn.setIcon(svg_icon("export", sec_color, 15))
        self.single.fetch_btn.setIcon(svg_icon("search", "#ffffff", 15))
        self.single.download_btn.setIcon(svg_icon("download", "#ffffff", 16))
        self.single.bookmark_btn.setIcon(svg_icon("bookmark", sec_color, 15))
        self.batch.download_btn.setIcon(svg_icon("download", "#ffffff", 16))
        self.playlist.fetch_btn.setIcon(svg_icon("search", sec_color, 15))
        self.playlist.download_btn.setIcon(svg_icon("download", "#ffffff", 16))
        self.playlist.bookmark_btn.setIcon(svg_icon("bookmark", sec_color, 15))
        self.bookmarks.download_selected_btn.setIcon(svg_icon("download", "#ffffff", 16))
        self.bookmarks.download_all_btn.setIcon(svg_icon("download", sec_color, 16))
        self.bookmarks.remove_selected_btn.setIcon(svg_icon("trash", "#ffffff", 15))
        self.bookmarks.remove_all_btn.setIcon(svg_icon("trash", "#ffffff", 15))
        self.audio.fetch_btn.setIcon(svg_icon("search", sec_color, 15))
        self.audio.download_btn.setIcon(svg_icon("download", "#ffffff", 16))
        self.convert.convert_btn.setIcon(svg_icon("convert", "#ffffff", 16))
        self.tools.fetch_silent_btn.setIcon(svg_icon("search", "#ffffff", 15))
        self.tools.download_silent_btn.setIcon(svg_icon("download", "#ffffff", 16))

    def _change_theme(self, theme: str) -> None:
        app = QApplication.instance()
        apply_theme(app, theme)
        save_theme(theme)
        self._theme = theme
        self._apply_icons(theme)

    def _change_error_mode(self, _index: int) -> None:
        mode = str(self.settings_page.error_mode.currentData() or "user")
        self._error_mode = mode if mode in ("user", "developer") else "user"
        save_error_mode(self._error_mode)

    def _change_compatible_names(self, enabled: bool) -> None:
        self._compatible_names = bool(enabled)
        save_compatible_filenames(self._compatible_names)

    def _about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {APP_VERSION}<br>"
            f"Author: Tushar Kumar<br><br>"
            "Desktop YouTube downloader. The original CLI (<code>python main.py</code>) remains available.<br><br>"
            "Public playlists are read directly; Chrome or Firefox is only used as a fallback. "
            "FFmpeg is bundled with the Windows build.",
        )

    def _fetch_single_res(self) -> None:
        url = self.single.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return
        save_last_url(url)

        def ok(payload):
            items = payload.get("resolutions", [])
            self.single.resolutions.clear()
            self.single.resolutions.addItems(items)
            self.single.set_preview(
                url,
                payload.get("title", ""),
                payload.get("thumbnail_bytes", b""),
                author=payload.get("author", ""),
                length_seconds=payload.get("length_seconds", 0),
            )
            if not items:
                QMessageBox.warning(
                    self,
                    APP_NAME,
                    "This video might be recently uploaded. Try after 24 hours or use Blazing Fast.",
                )

        self._run(fetch_resolutions_with_preview, url, self.single.blazing(), on_ok=ok)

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

        self._run(
            download_single_video,
            url,
            res,
            blazing,
            self.output_dir(),
            self._compatible_names,
            on_ok=ok,
        )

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
            QMessageBox.warning(self, APP_NAME, "Add at least one YouTube URL before downloading.")
            return
        out = self.output_dir()
        if self.batch.as_video.isChecked():
            res = self.batch.resolution.currentText()
            def ok(results):
                if results:
                    self._show_result(results[-1]["path"], results[-1].get("title", ""))
                self._append_log(f"Finished {len(results)} video(s).")

            self._run(download_batch_videos, urls, res, out, self._compatible_names, on_ok=ok)
        else:
            target_kbps = self.batch.audio_bitrate.currentData()
            convert_to_mp3 = bool(self.batch.audio_format.currentData())
            compat = self._compatible_names

            def run_audio_batch():
                cancel = current_cancel()
                results = []
                failed = 0
                for index, url in enumerate(urls, start=1):
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                    emit_log(f"Downloading {index}/{len(urls)}")
                    try:
                        results.append(
                            download_audio_choice(
                                url,
                                None,
                                False,
                                out,
                                target_kbps=target_kbps,
                                convert_to_mp3=convert_to_mp3,
                                compatible_names=compat,
                            )
                        )
                    except CancelledError:
                        raise
                    except Exception as exc:
                        if cancel is not None and cancel.is_set():
                            raise CancelledError("Cancelled") from exc
                        failed += 1
                        emit_log(f"Skipped {index}/{len(urls)} ({exc.__class__.__name__}: {exc})")
                        continue
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                if failed:
                    emit_log(f"Summary: {len(results)} downloaded, {failed} skipped/failed.")
                return results

            def ok(results):
                if results:
                    self._show_result(results[-1]["path"], results[-1].get("title", ""))

            self._run(run_audio_batch, on_ok=ok)

    def _fetch_playlist(self) -> None:
        url = self.playlist.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a public playlist URL.")
            return

        def ok(entries):
            self.playlist.set_videos(url, entries)
            self._append_log(f"Loaded {len(entries)} playlist video(s).")

        self._run(fetch_playlist_entries, url, on_ok=ok)

    def _download_playlist(self) -> None:
        url = self.playlist.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a public playlist URL.")
            return
        preselected: list[str] | None = None
        if self.playlist.loaded_url() == url:
            preselected = self.playlist.selected_urls()
            if not preselected:
                QMessageBox.warning(self, APP_NAME, "Select at least one video to download.")
                return
        as_audio = self.playlist.as_audio.isChecked()
        target_kbps = self.playlist.audio_bitrate.currentData()
        convert_to_mp3 = bool(self.playlist.audio_format.currentData())
        res = self.playlist.resolution.currentText()
        out = self.output_dir()
        compat = self._compatible_names

        def run():
            cancel = current_cancel()

            def check_cancel():
                if cancel is not None and cancel.is_set():
                    raise CancelledError("Cancelled")

            check_cancel()
            links = preselected if preselected is not None else fetch_playlist_urls(url)
            check_cancel()
            if as_audio:
                results = []
                failed = 0
                for index, item in enumerate(links, start=1):
                    check_cancel()
                    emit_log(f"Downloading {index}/{len(links)}")
                    try:
                        results.append(
                            download_audio_choice(
                                item,
                                None,
                                False,
                                out,
                                target_kbps=target_kbps,
                                convert_to_mp3=convert_to_mp3,
                                compatible_names=compat,
                            )
                        )
                    except CancelledError:
                        raise
                    except Exception as exc:
                        check_cancel()
                        failed += 1
                        emit_log(f"Skipped {index}/{len(links)} ({exc.__class__.__name__}: {exc})")
                        continue
                    check_cancel()
                if failed:
                    emit_log(f"Summary: {len(results)} downloaded, {failed} skipped/failed.")
            else:
                results = download_batch_videos(links, res, out, compatible_names=compat) if compat else download_batch_videos(links, res, out)
            check_cancel()
            return results

        def ok(results):
            if results:
                last = results[-1]
                self._show_result(last.get("path", ""), last.get("title", ""))
                self._append_log("Download complete.")
            else:
                self._append_log("No videos were downloaded.")
                self.result_label.setText("No videos were downloaded.")

        self._run(run, on_ok=ok)

    def _refresh_bookmarks(self) -> None:
        self.bookmarks.set_items(read_bookmarks(bookmarks_file_gui()))

    def _show_toast(self, message: str, kind: str = "success") -> None:
        """Show a crisp, non-blocking rounded toast pill that fades in and out."""
        toast = getattr(self, "_toast", None)
        if toast is None:
            toast = QLabel(self)
            toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            toast.setWordWrap(False)
            toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
            effect = QGraphicsOpacityEffect(toast)
            toast.setGraphicsEffect(effect)
            self._toast = toast
            self._toast_effect = effect
            self._toast_anim = QPropertyAnimation(effect, b"opacity", self)
            self._toast_timer = QTimer(self)
            self._toast_timer.setSingleShot(True)
            self._toast_timer.timeout.connect(self._fade_out_toast)
            self._toast_hiding = False
        if kind == "success":
            bg = "#238636"
        elif kind == "warn":
            bg = "#9e6a03"
        else:
            bg = "#1f6feb"
        toast.setStyleSheet(
            f"background: {bg}; color: #ffffff; font-weight: 600; font-size: 9.5pt;"
            "border-radius: 10px; padding: 9px 16px;"
        )
        short = message if len(message) <= 68 else message[:65] + "…"
        toast.setText(short)
        toast.adjustSize()
        x = max(16, (self.width() - toast.width()) // 2)
        y = max(16, self.height() - toast.height() - 108)
        toast.move(x, y)
        toast.raise_()
        toast.show()
        self._toast_timer.stop()
        self._toast_anim.stop()
        if self._toast_hiding:
            self._toast_hiding = False
            self._toast_anim.finished.disconnect(toast.hide)
        self._toast_anim.setDuration(180)
        self._toast_anim.setStartValue(0.0)
        self._toast_anim.setEndValue(1.0)
        self._toast_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._toast_anim.start()
        self._toast_timer.start(1800)

    def _fade_out_toast(self) -> None:
        toast = getattr(self, "_toast", None)
        if toast is None:
            return
        self._toast_anim.stop()
        self._toast_anim.setDuration(280)
        self._toast_anim.setStartValue(self._toast_effect.opacity())
        self._toast_anim.setEndValue(0.0)
        self._toast_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        if not self._toast_hiding:
            self._toast_hiding = True
            self._toast_anim.finished.connect(toast.hide)
        self._toast_anim.start()

    def _flash_button(self, btn: QPushButton, temp_text: str, temp_name: str = "success") -> None:
        """Briefly flash a button to confirm an action with a smooth visual reset."""
        if getattr(btn, "_flashing", False):
            return
        btn._flashing = True  # type: ignore[attr-defined]
        orig_text = btn.text()
        orig_name = btn.objectName()
        orig_icon = btn.icon()
        btn.setText(temp_text)
        btn.setObjectName(temp_name)
        btn.setIcon(svg_icon("bookmark", "#ffffff", 15))
        btn.style().unpolish(btn)
        btn.style().polish(btn)

        def _restore():
            try:
                btn.setText(orig_text)
                btn.setObjectName(orig_name)
                btn.setIcon(orig_icon)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                btn._flashing = False  # type: ignore[attr-defined]
            except RuntimeError:
                pass

        QTimer.singleShot(1400, _restore)

    def _bookmark_single(self) -> None:
        url = self.single.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL first.")
            return
        title = self.single.preview_title.text().strip() or url
        added, items = add_bookmarks(bookmarks_file_gui(), [{"url": url, "title": title}])
        self.bookmarks.set_items(items)
        if added:
            self._append_log(f"Bookmarked: {title}")
            self._flash_button(self.single.bookmark_btn, "Saved!", "success")
            self._show_toast(f"✓ Bookmarked: {title}", "success")
        else:
            self._append_log("This video is already in Bookmarks.")
            self._flash_button(self.single.bookmark_btn, "Already saved", "secondary")
            self._show_toast("Already in Bookmarks", "info")

    def _bookmark_playlist_selected(self) -> None:
        url = self.playlist.url.text().strip()
        if not url or self.playlist.loaded_url() != url:
            QMessageBox.information(self, APP_NAME, "Click Fetch playlist first so video titles can be bookmarked.")
            return
        entries = self.playlist.selected_entries()
        if not entries:
            QMessageBox.warning(self, APP_NAME, "Select at least one video to bookmark.")
            return
        added, items = add_bookmarks(bookmarks_file_gui(), entries)
        self.bookmarks.set_items(items)
        self._append_log(f"Added {added} new bookmark(s) ({len(entries) - added} already saved).")
        if added:
            self._flash_button(self.playlist.bookmark_btn, f"Saved {added}!", "success")
            self._show_toast(f"✓ Saved {added} video(s) to Bookmarks", "success")
        else:
            self._flash_button(self.playlist.bookmark_btn, "Already saved", "secondary")
            self._show_toast("Selected videos are already in Bookmarks", "info")

    def _remove_bookmarks(self, only_selected: bool) -> None:
        path = bookmarks_file_gui()
        if only_selected:
            urls = self.bookmarks.selected_urls()
            if not urls:
                QMessageBox.warning(self, APP_NAME, "Select at least one bookmark to remove.")
                return
            answer = QMessageBox.question(
                self,
                APP_NAME,
                f"Remove {len(urls)} selected bookmark(s)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            removed, items = remove_bookmarks(path, urls)
            self.bookmarks.set_items(items)
            self._append_log(f"Removed {removed} bookmark(s).")
        else:
            urls = self.bookmarks.all_urls()
            if not urls:
                return
            answer = QMessageBox.question(
                self,
                APP_NAME,
                f"Remove all {len(urls)} bookmark(s)? This cannot be undone.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            clear_bookmarks(path)
            self.bookmarks.set_items([])
            self._append_log("All bookmarks removed.")

    def _download_bookmarks(self, only_selected: bool) -> None:
        urls = self.bookmarks.selected_urls() if only_selected else self.bookmarks.all_urls()
        if not urls:
            QMessageBox.warning(
                self,
                APP_NAME,
                "Select at least one bookmark to download." if only_selected else "No bookmarks saved yet.",
            )
            return
        out = self.output_dir()
        if self.bookmarks.as_video.isChecked():
            res = self.bookmarks.resolution.currentText()

            def ok(results):
                if results:
                    last = results[-1]
                    self._show_result(last.get("path", ""), last.get("title", ""))
                    self._append_log("Download complete.")
                else:
                    self._append_log("No videos were downloaded.")
                    self.result_label.setText("No videos were downloaded.")

            self._run(download_batch_videos, urls, res, out, self._compatible_names, on_ok=ok)
        else:
            compat = self._compatible_names

            def run_audio_bookmarks():
                cancel = current_cancel()
                results = []
                failed = 0
                for index, item in enumerate(urls, start=1):
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                    emit_log(f"Downloading {index}/{len(urls)}")
                    try:
                        results.append(
                            download_audio_choice(
                                item,
                                None,
                                False,
                                out,
                                target_kbps=192,
                                convert_to_mp3=True,
                                compatible_names=compat,
                            )
                        )
                    except CancelledError:
                        raise
                    except Exception as exc:
                        if cancel is not None and cancel.is_set():
                            raise CancelledError("Cancelled") from exc
                        failed += 1
                        emit_log(f"Skipped {index}/{len(urls)} ({exc.__class__.__name__}: {exc})")
                        continue
                    if cancel is not None and cancel.is_set():
                        raise CancelledError("Cancelled")
                if failed:
                    emit_log(f"Summary: {len(results)} downloaded, {failed} skipped/failed.")
                return results

            def ok(results):
                if results:
                    last = results[-1]
                    self._show_result(last.get("path", ""), last.get("title", ""))
                    self._append_log("Download complete.")
                else:
                    self._append_log("No audio tracks were downloaded.")
                    self.result_label.setText("No audio tracks were downloaded.")

            self._run(run_audio_bookmarks, on_ok=ok)

    def _fetch_audio(self) -> None:
        url = self.audio.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return

        def ok(payload):
            title = payload.get("title", "")
            items = payload.get("items", [])
            self.audio.qualities.clear()
            for item in items:
                track = f" — {item['track']}" if item.get("track") else ""
                if item.get("is_default") and "original" not in track.lower():
                    track = f"{track} (original)" if track else " (original)"
                self.audio.qualities.addItem(
                    f"{item['index']}. {item['abr']} - {item['mime']} - {item['codec']}{track}",
                    item["index"],
                )
            self.audio.set_preview(
                url,
                title,
                payload.get("thumbnail_bytes", b""),
                author=payload.get("author", ""),
                length_seconds=payload.get("length_seconds", 0),
            )
            self._append_log(f"Title: {title}")

        self._run(list_audio_streams_with_preview, url, on_ok=ok)

    def _download_audio(self) -> None:
        url = self.audio.url.text().strip()
        if not url:
            QMessageBox.warning(self, APP_NAME, "Enter a video URL.")
            return
        use_default = self.audio.use_default.isChecked()
        index = self.audio.qualities.currentData()
        convert_to_mp3 = bool(self.audio.audio_format.currentData())
        if not use_default and index is None:
            QMessageBox.warning(self, APP_NAME, "Fetch qualities and pick one, or use the default 128kbps option.")
            return

        def ok(result):
            self._show_result(result["path"], result.get("title", ""))

        self._run(
            download_audio_choice,
            url,
            index,
            use_default,
            self.output_dir(),
            None,
            convert_to_mp3,
            self._compatible_names,
            on_ok=ok,
        )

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

    def _set_online_state(self, online: bool) -> None:
        was_online = getattr(self, "_is_online", True)
        self._is_online = online
        self.offline_banner.setVisible(not online)
        if not online and was_online:
            self._append_log("You are offline — check your internet connection.")
            self._show_toast("You are offline — check your internet connection", "warn")
        elif online and not was_online:
            self._append_log("Back online.")
            self._show_toast("✓ Back online", "success")

    def _probe_connectivity_async(self) -> None:
        import socket
        import threading

        def _check():
            online = False
            for host in ("8.8.8.8", "1.1.1.1"):
                try:
                    with socket.create_connection((host, 53), timeout=1.5):
                        online = True
                        break
                except OSError:
                    continue
            try:
                self.connectivity_changed.emit(online)
            except RuntimeError:
                pass

        threading.Thread(target=_check, daemon=True, name="dragon-netcheck").start()

    def closeEvent(self, event) -> None:
        if hasattr(self, "_net_timer"):
            self._net_timer.stop()
        if self.jobs.busy:
            answer = QMessageBox.question(
                self,
                APP_NAME,
                "A download is currently running. Cancel it and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.jobs.cancel()
        save_geometry(self.saveGeometry())
        current_out = self.output_row.path()
        if current_out:
            save_output_dir(current_out)
        super().closeEvent(event)


def run() -> int:
    import os

    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                f"TusharKumar.{APP_NAME}.{APP_VERSION}"
            )
        except Exception:
            pass
    app = QApplication.instance() or QApplication([])
    apply_theme(app, load_theme())
    ico = icon_path()
    if ico.is_file():
        app.setWindowIcon(QIcon(str(ico)))
    window = MainWindow()
    window.show()
    return app.exec()
