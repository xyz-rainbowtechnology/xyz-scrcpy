import re
import unittest

# The regex patterns we fixed in bin/menu.py and bin/monitor.py
# bin/menu.py: rf"(scrcpy|scrcpy\.exe).*-s\s+{re.escape(serial)}(?:\s|$)"
# bin/monitor.py: r"[\\/]scrcpy(\.exe)?(?:\s|$)"

class RegexTests(unittest.TestCase):
    def test_wireless_serial_kill_scrcpy_pattern(self):
        serial = "192.168.1.5:5555"
        pat = re.compile(rf"(scrcpy|scrcpy\.exe).*-s\s+{re.escape(serial)}(?:\s|$)", re.I)

        cmd1 = "scrcpy -s 192.168.1.5:5555"
        cmd2 = "scrcpy -s 192.168.1.5:5555 --render-driver=software"
        cmd3 = "scrcpy -s 192.168.1.5:55551" # Should not match

        self.assertTrue(bool(pat.search(cmd1)))
        self.assertTrue(bool(pat.search(cmd2)))
        self.assertFalse(bool(pat.search(cmd3)))

    def test_monitor_scrcpy_path_pattern(self):
        pat = re.compile(r"[\\/]scrcpy(\.exe)?(?:\s|$)", re.I)

        cmd1 = "/usr/bin/scrcpy -s mydevice"
        cmd2 = "C:\\path\\to\\scrcpy.exe --render-driver=software"
        cmd3 = "/usr/bin/scrcpy123" # Should not match

        self.assertTrue(bool(pat.search(cmd1)))
        self.assertTrue(bool(pat.search(cmd2)))
        self.assertFalse(bool(pat.search(cmd3)))

if __name__ == "__main__":
    unittest.main()
