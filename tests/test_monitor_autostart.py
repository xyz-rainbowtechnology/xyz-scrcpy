import unittest

from tests.test_monitor_behavior import run_monitor_test


class MonitorAutostartTests(unittest.TestCase):
    def test_run_loop_auto_start_opens_menu_without_auto_discover(self):
        proc = run_monitor_test(
            {
                "TEST_PREV_SERIALS": "",
                "TEST_CURR_SERIALS": "ABC123",
                "TEST_AUTO_START": "true",
                "TEST_AUTO_DISCOVER": "false",
                "TEST_PAUSE_ACTIVE": "false",
            }
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("OPEN_TERMINAL", proc.stdout)

if __name__ == "__main__":
    unittest.main()
