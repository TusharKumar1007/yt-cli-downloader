import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.text import sanitize_filename, sanitize_title
from gui.bootstrap import app_data_dir, get_ffmpeg_path, resource_path


class HelperTests(unittest.TestCase):
    def test_gui_helpers_delegate_to_core(self):
        from gui.bootstrap import icon_path, logo_png_path, logo_svg_path

        self.assertEqual(sanitize_title('a<>:"/\\|?*\'b'), "ab")
        self.assertNotIn("!", sanitize_filename("hi!"))
        self.assertTrue(app_data_dir().is_dir())
        self.assertIsInstance(get_ffmpeg_path(), str)
        self.assertTrue(icon_path().is_file())
        self.assertTrue(logo_png_path().is_file())
        self.assertTrue(logo_svg_path().is_file())
        self.assertGreater(icon_path().stat().st_size, 1000)


class UiPolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _make_window(self, tmp_dir: str):
        from gui.main_window import MainWindow

        tmp = Path(tmp_dir)
        out_dir = tmp / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        links = tmp / "ytlinks.txt"
        links.write_text("", encoding="utf-8")
        temp_log = tmp / "temp_links.txt"
        temp_log.write_text("", encoding="utf-8")
        patches = [
            patch("gui.main_window.last_output_dir", return_value=str(out_dir)),
            patch("gui.main_window.save_output_dir"),
            patch("gui.main_window.save_geometry"),
            patch("gui.main_window.load_geometry", return_value=None),
            patch("gui.main_window.temp_links_file", return_value=temp_log),
            patch("gui.main_window.bookmarks_file_gui", return_value=tmp / "bookmarks.json"),
            patch("gui.main_window.load_error_mode", return_value="user"),
            patch("gui.main_window.save_error_mode"),
            patch("gui.pages.last_links_file", return_value=str(links)),
            patch("gui.pages.save_links_file"),
        ]
        for p in patches:
            p.start()
        return MainWindow(), patches

    def test_contextual_control_states_and_themes(self):
        from gui.theme import apply_theme

        with tempfile.TemporaryDirectory() as tmp:
            window, patches = self._make_window(tmp)
            try:
                # Window icon loaded from new dragon.ico
                self.assertFalse(window.windowIcon().isNull())

                # Fetch resolutions buttons use green success style
                self.assertEqual(window.single.fetch_btn.objectName(), "success")
                self.assertEqual(window.tools.fetch_silent_btn.objectName(), "success")

                # Progress bar holds 100% after successful completion and resets to 0% on cancel/new start
                window._set_busy(True)
                self.assertEqual(window.progress.minimum(), 0)
                self.assertEqual(window.progress.maximum(), 0)
                window._set_busy(False, keep_progress=True)
                self.assertEqual(window.progress.maximum(), 100)
                self.assertEqual(window.progress.value(), 100)
                window._set_busy(True)
                self.assertEqual(window.progress.value(), 0)
                window._set_busy(False, keep_progress=False)
                self.assertEqual(window.progress.value(), 0)

                # SinglePage play-after only enabled in High Quality mode
                self.assertFalse(window.single.open_after.isEnabled())
                window.single.more.setChecked(True)
                self.assertTrue(window.single.open_after.isEnabled())

                # PlaylistPage resolution combo only enabled for Video
                self.assertFalse(window.playlist.resolution.isEnabled())
                window.playlist.as_video.setChecked(True)
                self.assertTrue(window.playlist.resolution.isEnabled())

                # BatchPage toggles resolution vs audio bitrate/format
                self.assertTrue(window.batch.resolution.isEnabled())
                self.assertFalse(window.batch.audio_bitrate.isEnabled())
                self.assertFalse(window.batch.audio_format.isEnabled())
                window.batch.as_audio.setChecked(True)
                self.assertFalse(window.batch.resolution.isEnabled())
                self.assertTrue(window.batch.audio_bitrate.isEnabled())
                self.assertTrue(window.batch.audio_format.isEnabled())

                # AudioPage disables manual quality controls when default is checked
                self.assertTrue(window.audio.qualities.isEnabled())
                window.audio.use_default.setChecked(True)
                self.assertFalse(window.audio.qualities.isEnabled())
                self.assertFalse(window.audio.fetch_btn.isEnabled())

                # Result buttons disabled initially, enabled after valid result
                self.assertFalse(window.copy_btn.isEnabled())
                self.assertFalse(window.open_btn.isEnabled())
                fake_file = Path(tmp) / "done.mp4"
                fake_file.write_bytes(b"ok")
                window._show_result(str(fake_file), "Done")
                self.assertTrue(window.copy_btn.isEnabled())
                self.assertTrue(window.open_btn.isEnabled())

                # Log starts collapsed by default and toggles cleanly with resizable splitter
                self.assertTrue(window.log_wrap.isHidden())
                self.assertEqual(window.toggle_log_btn.text(), "Show log")
                self.assertGreaterEqual(window.split.handleWidth(), 6)
                window._toggle_log()
                self.assertFalse(window.log_wrap.isHidden())
                self.assertEqual(window.toggle_log_btn.text(), "Hide log")
                window._toggle_log()
                self.assertTrue(window.log_wrap.isHidden())
                self.assertEqual(window.toggle_log_btn.text(), "Show log")

                # Compatible ASCII filenames setting is OFF by default
                self.assertFalse(window.settings_page.compatible_names.isChecked())

                # Both themes apply without error
                apply_theme(self.app, "light")
                apply_theme(self.app, "dark")
            finally:
                window.close()
                for p in patches:
                    p.stop()

    def test_playlist_preview_selection_and_reset_on_url_change(self):
        from PySide6.QtCore import Qt

        with tempfile.TemporaryDirectory() as tmp:
            window, patches = self._make_window(tmp)
            try:
                url = "https://www.youtube.com/playlist?list=PLPREVIEW"
                items = [
                    {"url": "https://www.youtube.com/watch?v=11111111111", "title": "First Video"},
                    {"url": "https://www.youtube.com/watch?v=22222222222", "title": "Second Video"},
                    {"url": "https://www.youtube.com/watch?v=33333333333", "title": "Third Video"},
                ]
                urls_only = [e["url"] for e in items]
                window.playlist.url.setText(url)
                window.playlist.set_videos(url, items)
                self.assertEqual(window.playlist.loaded_url(), url)
                self.assertEqual(window.playlist.video_list.count(), 3)
                self.assertEqual(window.playlist.video_list.item(0).text(), "1. First Video")
                self.assertEqual(window.playlist.video_list.item(0).toolTip(), urls_only[0])
                self.assertEqual(window.playlist.selected_urls(), urls_only)
                self.assertIn("3 of 3", window.playlist.count_label.text())

                # Uncheck second item
                window.playlist.video_list.item(1).setCheckState(Qt.CheckState.Unchecked)
                self.assertEqual(window.playlist.selected_urls(), [urls_only[0], urls_only[2]])
                self.assertIn("2 of 3", window.playlist.count_label.text())

                # Select none / all
                window.playlist.set_all_checked(False)
                self.assertEqual(window.playlist.selected_urls(), [])
                window.playlist.set_all_checked(True)
                self.assertEqual(len(window.playlist.selected_urls()), 3)

                # Changing URL clears stale preview
                window.playlist.url.setText("https://www.youtube.com/playlist?list=PLOTHER")
                self.assertEqual(window.playlist.loaded_url(), "")
                self.assertEqual(window.playlist.video_list.count(), 0)
            finally:
                window.close()
                for p in patches:
                    p.stop()

    def test_error_display_modes_user_vs_developer(self):
        from urllib.error import HTTPError
        from gui.services import friendly_pytube_error

        err = HTTPError("https://example.com", 403, "Forbidden", {}, None)
        user_msg = friendly_pytube_error(err, dev_mode=False)
        dev_msg = friendly_pytube_error(err, dev_mode=True)
        self.assertNotIn("HTTPError", user_msg)
        self.assertNotIn("pip install", user_msg)
        self.assertIn("403", dev_msg)
        self.assertIn("pytubefix", dev_msg)

        generic_user = friendly_pytube_error(RuntimeError("internal boom"), dev_mode=False)
        generic_dev = friendly_pytube_error(RuntimeError("internal boom"), dev_mode=True)
        self.assertNotIn("internal boom", generic_user)
        self.assertIn("RuntimeError: internal boom", generic_dev)

        with tempfile.TemporaryDirectory() as tmp:
            window, patches = self._make_window(tmp)
            try:
                # User mode hides low-level retry noise and simplifies skip error text
                window._error_mode = "user"
                self.assertIsNone(window._format_log_for_mode("Client default failed (HTTPError). Retrying with ANDROID_VR..."))
                self.assertEqual(
                    window._format_log_for_mode("Skipped 5/455 (RegexMatchError: cipher not found)"),
                    "Skipped 5/455 (skipped — video unavailable or failed).",
                )

                # Developer mode preserves full diagnostic details
                window._error_mode = "developer"
                retry_line = "Client default failed (HTTPError). Retrying with ANDROID_VR..."
                skip_line = "Skipped 5/455 (RegexMatchError: cipher not found)"
                self.assertEqual(window._format_log_for_mode(retry_line), retry_line)
                self.assertEqual(window._format_log_for_mode(skip_line), skip_line)
            finally:
                window.close()
                for p in patches:
                    p.stop()

    def test_video_thumbnail_preview_set_and_clear(self):
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QImage

        img = QImage(32, 18, QImage.Format.Format_ARGB32)
        img.fill(0xFF1F6FEB)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        png_bytes = bytes(buf.data())

        with tempfile.TemporaryDirectory() as tmp:
            window, patches = self._make_window(tmp)
            try:
                url = "https://www.youtube.com/watch?v=thumb123456"
                window.single.url.setText(url)
                window.single.set_preview(url, "Cool Video Title", png_bytes, author="Cool Channel", length_seconds=125)
                self.assertFalse(window.single.preview_card.isHidden())
                self.assertEqual(window.single.preview_title.text(), "Cool Video Title")
                self.assertIn("Cool Channel", window.single.preview_meta.text())
                self.assertIn("2:05", window.single.preview_meta.text())
                self.assertFalse(window.single.preview_thumb.pixmap().isNull())

                # Changing URL clears stale thumbnail preview
                window.single.url.setText("https://www.youtube.com/watch?v=other999999")
                self.assertTrue(window.single.preview_card.isHidden())

                # AudioPage preview behaves the same
                window.audio.url.setText(url)
                window.audio.set_preview(url, "Cool Audio Track", png_bytes)
                self.assertFalse(window.audio.preview_card.isHidden())
                self.assertEqual(window.audio.preview_title.text(), "Cool Audio Track")

                # Offline banner toggles cleanly
                window._set_online_state(False)
                self.assertFalse(window.offline_banner.isHidden())
                window._set_online_state(True)
                self.assertTrue(window.offline_banner.isHidden())
            finally:
                window.close()
                for p in patches:
                    p.stop()

    def test_bookmarks_save_from_single_and_playlist_and_remove_confirm(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox

        with tempfile.TemporaryDirectory() as tmp:
            window, patches = self._make_window(tmp)
            try:
                # Initially empty -> action buttons disabled
                self.assertEqual(window.bookmarks.video_list.count(), 0)
                self.assertFalse(window.bookmarks.download_all_btn.isEnabled())
                self.assertFalse(window.bookmarks.remove_all_btn.isEnabled())

                # Bookmark from Single Video tab using fetched title
                s_url = "https://www.youtube.com/watch?v=single12345"
                window.single.url.setText(s_url)
                window.single.set_preview(s_url, "Single Title", b"")
                window._bookmark_single()
                self.assertEqual(window.bookmarks.video_list.count(), 1)
                self.assertEqual(window.bookmarks.video_list.item(0).text(), "1. Single Title")

                # Duplicate save does not duplicate entry
                window._bookmark_single()
                self.assertEqual(window.bookmarks.video_list.count(), 1)

                # Bookmark selected videos from Playlist tab with titles
                p_url = "https://www.youtube.com/playlist?list=PLBM"
                p_entries = [
                    {"url": "https://www.youtube.com/watch?v=pl111111111", "title": "PL One"},
                    {"url": "https://www.youtube.com/watch?v=pl222222222", "title": "PL Two"},
                ]
                window.playlist.url.setText(p_url)
                window.playlist.set_videos(p_url, p_entries)
                window.playlist.video_list.item(1).setCheckState(Qt.CheckState.Unchecked)
                window._bookmark_playlist_selected()
                self.assertEqual(window.bookmarks.video_list.count(), 2)
                self.assertEqual(window.bookmarks.video_list.item(1).text(), "2. PL One")
                self.assertTrue(window.bookmarks.download_all_btn.isEnabled())
                self.assertTrue(window.bookmarks.remove_all_btn.isEnabled())

                # Remove selected cancelled when user clicks No
                window.bookmarks.video_list.item(0).setCheckState(Qt.CheckState.Checked)
                self.assertTrue(window.bookmarks.remove_selected_btn.isEnabled())
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
                    window._remove_bookmarks(True)
                self.assertEqual(window.bookmarks.video_list.count(), 2)

                # Remove selected succeeds when user clicks Yes
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                    window._remove_bookmarks(True)
                self.assertEqual(window.bookmarks.video_list.count(), 1)

                # Remove all cancelled on No, cleared on Yes
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
                    window._remove_bookmarks(False)
                self.assertEqual(window.bookmarks.video_list.count(), 1)
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                    window._remove_bookmarks(False)
                self.assertEqual(window.bookmarks.video_list.count(), 0)
            finally:
                window.close()
                for p in patches:
                    p.stop()


if __name__ == "__main__":
    unittest.main()
