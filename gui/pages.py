from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gui.bootstrap import APP_AUTHOR, APP_NAME, APP_VERSION, get_ffmpeg_path, log_file_path
from gui.settings_store import last_links_file, last_url, save_links_file
from gui.widgets import PathRow


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #9aa0a6;")
    return label


class SinglePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        box = QGroupBox("Download a single video")
        form = QFormLayout(box)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url.setText(last_url())
        self.url.setToolTip("YouTube video URL")
        form.addRow("Video URL", self.url)
        self.fast = QRadioButton("Blazing Fast (limited resolutions, video/mp4)")
        self.more = QRadioButton("Fast / more FPS and resolutions (video/webm)")
        self.fast.setChecked(True)
        form.addRow("Mode", self.fast)
        form.addRow("", self.more)
        res_row = QHBoxLayout()
        self.resolutions = QComboBox()
        self.resolutions.setToolTip("Fetched from YouTube for this URL")
        self.fetch_btn = QPushButton("Fetch resolutions")
        self.fetch_btn.setObjectName("secondary")
        res_row.addWidget(self.resolutions, stretch=1)
        res_row.addWidget(self.fetch_btn)
        wrap = QWidget()
        wrap.setLayout(res_row)
        form.addRow("Resolution", wrap)
        self.open_after = QCheckBox("Play video when finished (more-res mode, same as CLI option 1)")
        form.addRow("", self.open_after)
        self.download_btn = QPushButton("Download")
        form.addRow("", self.download_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("Matches CLI menu 1. Combined file is named {title}z.mp4 in the output folder."))
        layout.addStretch()

    def blazing(self) -> bool:
        return self.fast.isChecked()


class BatchPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        box = QGroupBox("Batch download from a links file")
        form = QVBoxLayout(box)
        self.links_file = PathRow("Links file", mode="file", filters="Text files (*.txt);;All files (*.*)")
        self.links_file.set_path(last_links_file())
        self.links_file.edit.setToolTip("Same role as ytlinks.txt in the CLI (option 5 / 2 / 6)")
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
        self.links_edit.setPlaceholderText("One YouTube URL per line")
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
        qrow.addWidget(QLabel("Video resolution"))
        self.resolution = QComboBox()
        self.resolution.addItems(["720p", "360p", "480p", "1080p"])
        self.resolution.setToolTip("CLI default is 720p if you press Enter")
        qrow.addWidget(self.resolution)
        qrow.addWidget(QLabel("Audio default 128kbps AAC"))
        self.audio_default = QCheckBox("Use default quality for all")
        self.audio_default.setChecked(True)
        qrow.addWidget(self.audio_default)
        qrow.addStretch()
        form.addLayout(qrow)
        self.download_btn = QPushButton("Download all")
        form.addWidget(self.download_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("Matches CLI menu 2. Empty file → add links first (CLI option 5)."))
        layout.addStretch()

    def urls(self) -> list[str]:
        return [line.strip() for line in self.links_edit.toPlainText().splitlines() if line.strip()]

    def persist_path(self) -> None:
        save_links_file(self.links_file.path())


class PlaylistPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        box = QGroupBox("YouTube playlist")
        form = QFormLayout(box)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/playlist?list=...")
        self.url.setToolTip("Public playlist URL, for example youtube.com/playlist?list=...")
        form.addRow("Playlist URL", self.url)
        self.as_audio = QRadioButton("Audio (default 128kbps AAC)")
        self.as_video = QRadioButton("Video")
        self.as_audio.setChecked(True)
        form.addRow("Type", self.as_audio)
        form.addRow("", self.as_video)
        self.resolution = QComboBox()
        self.resolution.addItems(["720p", "360p", "480p", "1080p"])
        form.addRow("Video resolution", self.resolution)
        self.download_btn = QPushButton("Download playlist")
        form.addRow("", self.download_btn)
        layout.addWidget(box)
        layout.addWidget(
            _hint("Matches CLI menu 3. Public playlists are read directly. A browser is used only if that fails.")
        )
        layout.addStretch()


class AudioPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        box = QGroupBox("Audio only")
        form = QFormLayout(box)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/watch?v=...")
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
        self.use_default = QCheckBox("Use default 128kbps AAC (playlist/batch Y)")
        form.addRow("", self.use_default)
        self.download_btn = QPushButton("Download MP3")
        form.addRow("", self.download_btn)
        layout.addWidget(box)
        layout.addWidget(
            _hint("Matches CLI menu 4. Streams are converted to MP3 at 192 kbps with ffmpeg. Long files may look stuck.")
        )
        layout.addStretch()


class ConvertPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        box = QGroupBox("Convert MP4 to MP3")
        form = QFormLayout(box)
        self.source = PathRow("Video file", mode="file", filters="MP4 files (*.mp4);;All files (*.*)")
        form.addRow(self.source)
        self.mode = QComboBox()
        self.mode.addItem("High speed, same quality as in video", False)
        self.mode.addItem("Best quality 320 kbps", True)
        form.addRow("Mode", self.mode)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Leave blank to use the video file name")
        form.addRow("Output name", self.name)
        self.convert_btn = QPushButton("Convert")
        form.addRow("", self.convert_btn)
        layout.addWidget(box)
        layout.addWidget(_hint("Matches CLI menu 7. Output goes to the folder chosen in the header."))
        layout.addStretch()


class ToolsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._hls_tab(), "HLS (.m3u8)")
        tabs.addTab(self._combine_tab(), "Combine")
        tabs.addTab(self._uptune_tab(), "Uptune MP3")
        tabs.addTab(self._log_tab(), "Download log")
        layout.addWidget(tabs)

    def _hls_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.hls_url = QLineEdit()
        self.hls_url.setPlaceholderText("https://.../index.m3u8")
        form.addRow("m3u8 URL", self.hls_url)
        self.hls_name = QLineEdit()
        self.hls_name.setToolTip("Saved as this name .mp4 in the output folder")
        form.addRow("File name", self.hls_name)
        self.hls_btn = QPushButton("Download HLS")
        form.addRow("", self.hls_btn)
        form.addRow(_hint("Matches CLI advanced #"))
        return page

    def _combine_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.yt_silent_url = QLineEdit()
        self.yt_silent_url.setPlaceholderText("Optional: YouTube URL to download video without audio first")
        form.addRow("YouTube URL", self.yt_silent_url)
        self.silent_res = QComboBox()
        form.addRow("Silent video resolution", self.silent_res)
        self.fetch_silent_btn = QPushButton("Fetch resolutions")
        self.fetch_silent_btn.setObjectName("secondary")
        self.download_silent_btn = QPushButton("Download video without audio")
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
        form.addRow(_hint("Matches CLI advanced $. Works best if the video has no audio. Output is {name}z.mp4."))
        return page

    def _uptune_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.uptune_file = PathRow("MP3 file", mode="file", filters="MP3 files (*.mp3);;All files (*.*)")
        form.addRow(self.uptune_file)
        self.uptune_btn = QPushButton("Re-encode to 192 kbps")
        form.addRow("", self.uptune_btn)
        form.addRow(_hint("Matches CLI menu 8. Saves {name}_192kbps.mp3"))
        return page

    def _log_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_hint("Completed downloads recorded by the GUI (temp_links.txt in app data)."))
        self.temp_log = QPlainTextEdit()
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
        layout = QVBoxLayout(self)
        box = QGroupBox("Appearance")
        form = QFormLayout(box)
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light"])
        form.addRow("Theme", self.theme)
        layout.addWidget(box)
        paths = QGroupBox("Runtime")
        pform = QFormLayout(paths)
        self.ffmpeg_label = QLabel(get_ffmpeg_path())
        self.ffmpeg_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pform.addRow("ffmpeg", self.ffmpeg_label)
        self.log_label = QLabel(str(log_file_path()))
        self.log_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pform.addRow("Log file", self.log_label)
        layout.addWidget(paths)
        about = QGroupBox("About")
        aform = QVBoxLayout(about)
        aform.addWidget(QLabel(f"{APP_NAME} {APP_VERSION}"))
        aform.addWidget(QLabel(f"Author: {APP_AUTHOR}"))
        aform.addWidget(
            QLabel("Desktop GUI for the existing Dragon CLI. The command-line menu is unchanged.")
        )
        self.help_btn = QPushButton("Help / About")
        aform.addWidget(self.help_btn)
        layout.addWidget(about)
        layout.addStretch()


def confirm_clear(parent) -> bool:
    answer = QMessageBox.question(
        parent,
        APP_NAME,
        "Are you sure? This will empty the links file (same as typing yes in the CLI).",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes
