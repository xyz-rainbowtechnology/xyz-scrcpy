import subprocess
import unittest
from unittest.mock import patch

from bin import menu


class MenuSubprocessTests(unittest.TestCase):
    @patch("bin.menu.subprocess.check_output")
    def test_pactl_short_entries_handles_error(self, mock_check_output):
        mock_check_output.side_effect = subprocess.SubprocessError("Failed")
        result = menu._pactl_short_entries("sources")
        self.assertEqual(result, [])

    @patch("bin.menu.subprocess.check_output")
    @patch("bin.menu.sys.platform", "darwin")
    def test_audio_input_exists_handles_error_darwin(self, mock_check_output):
        mock_check_output.side_effect = subprocess.SubprocessError("Failed")
        result = menu.audio_input_exists("TestMic")
        self.assertFalse(result)

    @patch("bin.menu.subprocess.check_output")
    @patch("bin.menu.sys.platform", "win32")
    def test_audio_input_exists_handles_error_win(self, mock_check_output):
        mock_check_output.side_effect = subprocess.SubprocessError("Failed")
        result = menu.audio_input_exists("TestMic")
        self.assertFalse(result)

if __name__ == "__main__":
    unittest.main()
