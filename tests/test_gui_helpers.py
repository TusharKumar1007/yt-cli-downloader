import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gui.bootstrap import app_data_dir, get_ffmpeg_path, resource_path
from gui.textutil import sanitize_filename, sanitize_title


class HelperTests(unittest.TestCase):
    def test_gui_helpers_delegate_to_core(self):
        self.assertEqual(sanitize_title('a<>:"/\\|?*\'b'), "ab")
        self.assertNotIn("!", sanitize_filename("hi!"))
        self.assertTrue(app_data_dir().is_dir())
        self.assertIsInstance(get_ffmpeg_path(), str)
        self.assertTrue(resource_path("assets", "dragon.ico").is_file())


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
                # SinglePage play-after only enabled in High Quality mode
                self.assertFalse(window.single.open_after.isEnabled())
                window.single.more.setChecked(True)
                self.assertTrue(window.single.open_after.isEnabled())

                # PlaylistPage resolution combo only enabled for Video
                self.assertFalse(window.playlist.resolution.isEnabled())
                window.playlist.as_video.setChecked(True)
                self.assertTrue(window.playlist.resolution.isEnabled())

                # BatchPage toggles resolution vs audio default
                self.assertTrue(window.batch.resolution.isEnabled())
                self.assertFalse(window.batch.audio_default.isEnabled())
                window.batch.as_audio.setChecked(True)
                self.assertFalse(window.batch.resolution.isEnabled())
                self.assertTrue(window.batch.audio_default.isEnabled())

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

                # Log toggle hides and shows log cleanly
                window._toggle_log()
                self.assertTrue(window.log.isHidden())
                self.assertEqual(window.toggle_log_btn.text(), "Show log")
                window._toggle_log()
                self.assertFalse(window.log.isHidden())
                self.assertEqual(window.toggle_log_btn.text(), "Hide log")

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


if __name__ == "__main__":
    unittest.main()
