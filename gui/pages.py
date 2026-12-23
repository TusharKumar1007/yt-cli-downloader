from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gui.bootstrap import APP_AUTHOR, APP_NAME, APP_VERSION, get_ffmpeg_path, log_file_path, logo_png_path
from gui.settings_store import last_links_file, last_url, save_links_file
from gui.widgets import PathRow


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setProperty("role", "hint")
    return label


def _page_header(title: str, subtitle: str) -> QWidget:
    wrap = QWidget()
    layout = QVBoxLayout(wrap)
    layout.setContentsMargins(0, 0, 0, 4)
    layout.setSpacing(2)
    t = QLabel(title)
    t.setProperty("role", "title")
    s = QLabel(subtitle)
    s.setProperty("role", "subtitle")
    s.setWordWrap(True)
    layout.addWidget(t)
    layout.addWidget(s)
    return wrap


class SinglePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("Single video", "Fetch available formats and download one YouTube video."))
        box = QGroupBox("Video details")
        form = QFormLayout(box)
        form.setSpacing(10)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url.setText(last_url())
        self.url.setClearButtonEnabled(True)
        self.url.setToolTip("Paste a YouTube video URL and press Enter to fetch resolutions")
        form.addRow("Video URL", self.url)
        self.fast = QRadioButton("Blazing Fast (MP4, standard resolutions)")
        self.more = QRadioButton("High Quality (WebM, more FPS and resolutions)")
        self.fast.setChecked(True)
        form.addRow("Mode", self.fast)
        form.addRow("", self.more)
        res_row = QHBoxLayout()
        self.resolutions = QComboBox()
        self.resolutions.setToolTip("Resolutions fetched from YouTube for this video")
        self.fetch_btn = QPushButton("Fetch resolutions")
        self.fetch_btn.setObjectName("secondary")
        res_row.addWidget(self.resolutions, stretch=1)
        res_row.addWidget(self.fetch_btn)
        wrap = QWidget()
        wrap.setLayout(res_row)
        form.addRow("Resolution", wrap)
        self.open_after = QCheckBox("Play video when finished (High Quality mode)")
        form.addRow("", self.open_after)
        self.download_btn = QPushButton("Download video")
        form.addRow("", self.download_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("Saved as {title}z.mp4 in the selected output folder."))
        layout.addStretch()
        self.fast.toggled.connect(self._sync_mode)
        self._sync_mode()

    def _sync_mode(self) -> None:
        self.open_after.setEnabled(self.more.isChecked())

    def blazing(self) -> bool:
        return self.fast.isChecked()


class BatchPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("Batch download", "Download multiple YouTube links from a list or text file."))
        box = QGroupBox("Links list")
        form = QVBoxLayout(box)
        form.setSpacing(10)
        self.links_file = PathRow("Links file", mode="file", filters="Text files (*.txt);;All files (*.*)")
        self.links_file.set_path(last_links_file())
        self.links_file.edit.setToolTip("Text file storing one YouTube URL per line")
        form.addWidget(self.links_file)
        btns = QHBoxLayout()
        self.load_btn = QPushButton("Load file")
        self.load_btn.setObjectName("secondary")
        self.save_btn = QPushButton("Save file")
        self.save_btn.setObjectName("secondary")
        self.clear_btn = QPushButton("Clear file")
        self.clear_btn.setObjectName("danger")
        btns.addWidget(self.load_btn)
        btns.addWidget(self.save_btn)
        btns.addWidget(self.clear_btn)
        btns.addStretch()
        form.addLayout(btns)
        self.links_edit = QPlainTextEdit()
        self.links_edit.setPlaceholderText("Paste one YouTube URL per line")
        form.addWidget(self.links_edit)
        row = QHBoxLayout()
        self.as_video = QRadioButton("Download as video")
        self.as_audio = QRadioButton("Download as audio")
        self.as_video.setChecked(True)
        row.addWidget(self.as_video)
        row.addWidget(self.as_audio)
        row.addStretch()
        form.addLayout(row)
        qrow = QHBoxLayout()
        self.res_label = QLabel("Video resolution")
        qrow.addWidget(self.res_label)
        self.resolution = QComboBox()
        self.resolution.addItems(["720p", "360p", "480p", "1080p"])
        self.resolution.setToolTip("Preferred resolution (falls back to 720p if unavailable)")
        qrow.addWidget(self.resolution)
        self.audio_default = QCheckBox("Use default 128 kbps AAC for audio")
        self.audio_default.setChecked(True)
        qrow.addWidget(self.audio_default)
        qrow.addStretch()
        form.addLayout(qrow)
        self.download_btn = QPushButton("Download all")
        form.addWidget(self.download_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("Add or paste one URL per line, then click Download all."))
        layout.addStretch()
        self.as_video.toggled.connect(self._sync_mode)
        self._sync_mode()

    def _sync_mode(self) -> None:
        is_video = self.as_video.isChecked()
        self.res_label.setEnabled(is_video)
        self.resolution.setEnabled(is_video)
        self.audio_default.setEnabled(not is_video)

    def urls(self) -> list[str]:
        return [line.strip() for line in self.links_edit.toPlainText().splitlines() if line.strip()]

    def persist_path(self) -> None:
        save_links_file(self.links_file.path())


class PlaylistPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._loaded_url = ""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("YouTube playlist", "Preview videos or download all items from a public playlist."))

        box = QGroupBox("Playlist options")
        box_layout = QVBoxLayout(box)
        box_layout.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.setContentsMargins(0, 0, 0, 0)
        url_row.setSpacing(8)
        url_label = QLabel("Playlist URL")
        url_label.setMinimumWidth(90)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/playlist?list=...")
        self.url.setClearButtonEnabled(True)
        self.url.setToolTip("Public playlist URL containing list=")
        self.fetch_btn = QPushButton("Fetch playlist")
        self.fetch_btn.setObjectName("secondary")
        self.fetch_btn.setMinimumHeight(34)
        url_row.addWidget(url_label)
        url_row.addWidget(self.url, stretch=1)
        url_row.addWidget(self.fetch_btn)
        box_layout.addLayout(url_row)

        opts_row = QHBoxLayout()
        opts_row.setContentsMargins(0, 0, 0, 0)
        opts_row.setSpacing(14)
        fmt_label = QLabel("Format")
        fmt_label.setMinimumWidth(90)
        self.as_audio = QRadioButton("Audio (128 kbps AAC to MP3)")
        self.as_video = QRadioButton("Video")
        self.as_audio.setChecked(True)
        self.res_label = QLabel("Resolution")
        self.resolution = QComboBox()
        self.resolution.addItems(["720p", "360p", "480p", "1080p"])
        self.resolution.setMinimumWidth(92)
        opts_row.addWidget(fmt_label)
        opts_row.addWidget(self.as_audio)
        opts_row.addWidget(self.as_video)
        opts_row.addSpacing(12)
        opts_row.addWidget(self.res_label)
        opts_row.addWidget(self.resolution)
        opts_row.addStretch()
        box_layout.addLayout(opts_row)

        preview_bar = QHBoxLayout()
        preview_bar.setContentsMargins(0, 2, 0, 0)
        preview_bar.setSpacing(8)
        self.count_label = QLabel("Optional: click Fetch playlist to preview and select videos")
        self.count_label.setProperty("role", "hint")
        self.select_all_btn = QPushButton("Select all")
        self.select_all_btn.setObjectName("secondary")
        self.select_none_btn = QPushButton("Select none")
        self.select_none_btn.setObjectName("secondary")
        self.select_all_btn.setEnabled(False)
        self.select_none_btn.setEnabled(False)
        preview_bar.addWidget(self.count_label, stretch=1)
        preview_bar.addWidget(self.select_all_btn)
        preview_bar.addWidget(self.select_none_btn)
        box_layout.addLayout(preview_bar)

        self.video_list = QListWidget()
        self.video_list.setMinimumHeight(140)
        self.video_list.setUniformItemSizes(True)
        self.video_list.setVisible(False)
        box_layout.addWidget(self.video_list, stretch=1)

        layout.addWidget(box, stretch=1)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 6, 0, 0)
        self.download_btn = QPushButton("Download playlist")
        self.download_btn.setMinimumHeight(36)
        action_row.addWidget(self.download_btn)
        action_row.addStretch()
        layout.addLayout(action_row)

        self._hint_label = _hint("Public playlists are read directly. A headless browser is used only as a fallback.")
        layout.addWidget(self._hint_label)
        self._tail_spacer = True

        self.as_video.toggled.connect(self._sync_mode)
        self.select_all_btn.clicked.connect(lambda: self.set_all_checked(True))
        self.select_none_btn.clicked.connect(lambda: self.set_all_checked(False))
        self.video_list.itemChanged.connect(lambda _item: self._update_count())
        self.url.textChanged.connect(self._on_url_changed)
        self._sync_mode()

    def _sync_mode(self) -> None:
        is_video = self.as_video.isChecked()
        self.res_label.setEnabled(is_video)
        self.resolution.setEnabled(is_video)

    def _on_url_changed(self, text: str) -> None:
        if text.strip() != self._loaded_url:
            self._loaded_url = ""
            self.video_list.clear()
            self.video_list.setVisible(False)
            self.select_all_btn.setEnabled(False)
            self.select_none_btn.setEnabled(False)
            self.count_label.setText("Optional: click Fetch playlist to preview and select videos")

    def loaded_url(self) -> str:
        return self._loaded_url

    def set_videos(self, url: str, entries: list[dict] | list[str]) -> None:
        self._loaded_url = url.strip()
        self.video_list.blockSignals(True)
        self.video_list.clear()
        for idx, entry in enumerate(entries, start=1):
            if isinstance(entry, dict):
                item_url = str(entry.get("url", ""))
                title = str(entry.get("title", "")).strip() or item_url
            else:
                item_url = str(entry)
                title = item_url
            item = QListWidgetItem(f"{idx}. {title}")
            item.setToolTip(item_url)
            item.setData(Qt.ItemDataRole.UserRole, item_url)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.video_list.addItem(item)
        self.video_list.blockSignals(False)
        has_items = len(entries) > 0
        self.video_list.setVisible(has_items)
        self.select_all_btn.setEnabled(has_items)
        self.select_none_btn.setEnabled(has_items)
        self._update_count()

    def set_all_checked(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.video_list.blockSignals(True)
        for i in range(self.video_list.count()):
            self.video_list.item(i).setCheckState(state)
        self.video_list.blockSignals(False)
        self._update_count()

    def selected_urls(self) -> list[str]:
        picked: list[str] = []
        for i in range(self.video_list.count()):
            item = self.video_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                picked.append(str(item.data(Qt.ItemDataRole.UserRole)))
        return picked

    def _update_count(self) -> None:
        total = self.video_list.count()
        selected = len(self.selected_urls())
        self.count_label.setText(f"{selected} of {total} video(s) selected")


class AudioPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("Audio only", "Download a YouTube video's audio stream as a 192 kbps MP3."))
        box = QGroupBox("Audio stream")
        form = QFormLayout(box)
        form.setSpacing(10)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url.setClearButtonEnabled(True)
        form.addRow("Video URL", self.url)
        qrow = QHBoxLayout()
        self.qualities = QComboBox()
        self.fetch_btn = QPushButton("Fetch qualities")
        self.fetch_btn.setObjectName("secondary")
        qrow.addWidget(self.qualities, stretch=1)
        qrow.addWidget(self.fetch_btn)
        wrap = QWidget()
        wrap.setLayout(qrow)
        form.addRow("Quality", wrap)
        self.use_default = QCheckBox("Use default 128 kbps AAC stream")
        form.addRow("", self.use_default)
        self.download_btn = QPushButton("Download MP3")
        form.addRow("", self.download_btn)
        layout.addWidget(box)
        layout.addWidget(
            _hint("Downloaded audio is converted to MP3 (192 kbps) using FFmpeg. Long files may take a moment.")
        )
        layout.addStretch()
        self.use_default.toggled.connect(self._sync_mode)
        self._sync_mode()

    def _sync_mode(self) -> None:
        manual = not self.use_default.isChecked()
        self.qualities.setEnabled(manual)
        self.fetch_btn.setEnabled(manual)


class ConvertPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("Convert MP4 to MP3", "Extract audio from a local MP4 video file."))
        box = QGroupBox("Conversion settings")
        form = QFormLayout(box)
        form.setSpacing(10)
        self.source = PathRow("Video file", mode="file", filters="MP4 files (*.mp4);;All files (*.*)")
        form.addRow(self.source)
        self.mode = QComboBox()
        self.mode.addItem("Fast (same quality as video)", False)
        self.mode.addItem("Best quality (320 kbps)", True)
        form.addRow("Quality", self.mode)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Leave blank to keep the video file name")
        self.name.setClearButtonEnabled(True)
        form.addRow("Output name", self.name)
        self.convert_btn = QPushButton("Convert to MP3")
        form.addRow("", self.convert_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("The converted MP3 is saved to the selected output folder."))
        layout.addStretch()


class ToolsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(_page_header("Tools", "Utilities for HLS streams, combining media, MP3 encoding, and history."))
        tabs = QTabWidget()
        tabs.addTab(self._hls_tab(), "HLS (.m3u8)")
        tabs.addTab(self._combine_tab(), "Combine")
        tabs.addTab(self._uptune_tab(), "Uptune MP3")
        tabs.addTab(self._log_tab(), "History")
        layout.addWidget(tabs)

    def _hls_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setSpacing(10)
        self.hls_url = QLineEdit()
        self.hls_url.setPlaceholderText("https://.../index.m3u8")
        self.hls_url.setClearButtonEnabled(True)
        form.addRow("m3u8 URL", self.hls_url)
        self.hls_name = QLineEdit()
        self.hls_name.setPlaceholderText("Output file name (without .mp4)")
        self.hls_name.setToolTip("Saved as {name}.mp4 in the output folder")
        form.addRow("File name", self.hls_name)
        self.hls_btn = QPushButton("Download HLS")
        form.addRow("", self.hls_btn)
        form.addRow(_hint("Downloads an HLS playlist stream directly to MP4 using FFmpeg."))
        return page

    def _combine_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setSpacing(10)
        self.yt_silent_url = QLineEdit()
        self.yt_silent_url.setPlaceholderText("Optional: YouTube URL to download video without audio first")
        self.yt_silent_url.setClearButtonEnabled(True)
        form.addRow("YouTube URL", self.yt_silent_url)
        self.silent_res = QComboBox()
        form.addRow("Silent video resolution", self.silent_res)
        self.fetch_silent_btn = QPushButton("Fetch resolutions")
        self.fetch_silent_btn.setObjectName("secondary")
        self.download_silent_btn = QPushButton("Download video only")
        row = QHBoxLayout()
        row.addWidget(self.fetch_silent_btn)
        row.addWidget(self.download_silent_btn)
        wrap = QWidget()
        wrap.setLayout(row)
        form.addRow("", wrap)
        self.video_file = PathRow("Video", mode="file", filters="MP4 files (*.mp4);;All files (*.*)")
        self.audio_file = PathRow("Audio", mode="file", filters="MP3 files (*.mp3);;All files (*.*)")
        form.addRow(self.video_file)
        form.addRow(self.audio_file)
        self.combine_btn = QPushButton("Combine")
        form.addRow("", self.combine_btn)
        form.addRow(_hint("Works best when the video track has no existing audio. Saved as {name}z.mp4."))
        return page

    def _uptune_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setSpacing(10)
        self.uptune_file = PathRow("MP3 file", mode="file", filters="MP3 files (*.mp3);;All files (*.*)")
        form.addRow(self.uptune_file)
        self.uptune_btn = QPushButton("Re-encode to 192 kbps")
        form.addRow("", self.uptune_btn)
        form.addRow(_hint("Improves player compatibility and saves {name}_192kbps.mp3."))
        return page

    def _log_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(8)
        layout.addWidget(_hint("Completed downloads recorded by the desktop app."))
        self.temp_log = QPlainTextEdit()
        self.temp_log.setObjectName("logView")
        self.temp_log.setReadOnly(True)
        layout.addWidget(self.temp_log)
        row = QHBoxLayout()
        self.refresh_log_btn = QPushButton("Refresh")
        self.refresh_log_btn.setObjectName("secondary")
        self.copy_log_btn = QPushButton("Copy")
        self.copy_log_btn.setObjectName("secondary")
        row.addWidget(self.refresh_log_btn)
        row.addWidget(self.copy_log_btn)
        row.addStretch()
        layout.addLayout(row)
        return page


class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(2, 2, 10, 6)
        layout.setSpacing(12)
        layout.addWidget(_page_header("Settings", "Customize appearance, inspect runtime paths, and view app details."))

        box = QGroupBox("Appearance")
        form = QFormLayout(box)
        form.setContentsMargins(14, 18, 14, 14)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light"])
        self.theme.setMinimumHeight(32)
        form.addRow("Theme", self.theme)
        self.error_mode = QComboBox()
        self.error_mode.addItem("General user (simple errors)", "user")
        self.error_mode.addItem("Developer (detailed errors & retries)", "developer")
        self.error_mode.setMinimumHeight(32)
        form.addRow("Error display", self.error_mode)
        form.addRow("", _hint("Full technical logs are always saved to the log file below."))
        layout.addWidget(box)

        paths = QGroupBox("Runtime")
        pform = QFormLayout(paths)
        pform.setContentsMargins(14, 18, 14, 14)
        pform.setVerticalSpacing(10)
        pform.setHorizontalSpacing(14)
        ffmpeg_path = get_ffmpeg_path()
        self.ffmpeg_label = QLabel(ffmpeg_path)
        self.ffmpeg_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.ffmpeg_label.setWordWrap(True)
        ffmpeg_ok = Path(ffmpeg_path).is_file()
        self.ffmpeg_status = QLabel("Available" if ffmpeg_ok else "Not found at configured path")
        self.ffmpeg_status.setProperty("role", "badge-ok" if ffmpeg_ok else "badge-warn")
        pform.addRow("FFmpeg", self.ffmpeg_label)
        pform.addRow("Status", self.ffmpeg_status)
        self.log_label = QLabel(str(log_file_path()))
        self.log_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.log_label.setWordWrap(True)
        pform.addRow("Log file", self.log_label)
        layout.addWidget(paths)

        about = QGroupBox("About")
        aform = QVBoxLayout(about)
        aform.setContentsMargins(14, 18, 14, 14)
        aform.setSpacing(8)
        about_head = QHBoxLayout()
        about_head.setContentsMargins(0, 0, 0, 0)
        about_head.setSpacing(12)
        png = logo_png_path()
        if png.is_file():
            logo_lbl = QLabel()
            logo_lbl.setPixmap(
                QPixmap(str(png)).scaled(
                    48,
                    48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            about_head.addWidget(logo_lbl)
        about_meta = QVBoxLayout()
        about_meta.setSpacing(2)
        about_meta.addWidget(QLabel(f"{APP_NAME} {APP_VERSION}"))
        about_meta.addWidget(QLabel(f"Author: {APP_AUTHOR}"))
        about_head.addLayout(about_meta)
        about_head.addStretch()
        aform.addLayout(about_head)
        aform.addWidget(_hint("Desktop interface for the Dragon YouTube downloader. CLI mode (python main.py) remains unchanged."))
        self.help_btn = QPushButton("About Dragon")
        self.help_btn.setObjectName("secondary")
        self.help_btn.setMinimumHeight(34)
        aform.addWidget(self.help_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(about)

        layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)


def confirm_clear(parent) -> bool:
    answer = QMessageBox.question(
        parent,
        APP_NAME,
        "Clear all saved links from the links file? This cannot be undone.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes
