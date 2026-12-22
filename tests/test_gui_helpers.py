import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
