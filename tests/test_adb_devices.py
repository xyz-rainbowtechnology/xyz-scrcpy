"""Tests for adb devices -l parsing and listing benchmark note."""

# ruff: noqa: I001

import timeit
import unittest
from unittest.mock import patch

import tests._paths  # noqa: F401, E402
from xyz_scrcpy import adb_devices  # noqa: E402

SAMPLE_NO_DEVICES = """List of devices attached

"""

SAMPLE_UNAUTHORIZED = """List of devices attached
XYZ789	unauthorized usb:1 transport_id:2
"""

SAMPLE_NO_PERMISSIONS = """List of devices attached
NO_PERM_DEV	no permissions (user in plugdev group; are your udev rules wrong?)
"""

SAMPLE_OFFLINE = """List of devices attached
OFFLINE01	offline
"""

SAMPLE_SEVERAL = """List of devices attached
141a98fa	device usb:1 product:venus model:Mi_11 device:venus transport_id:1
192.168.1.5:5555	device product:redfin model:Pixel_5 device:redfin transport_id:2
emulator-5554	device product:sdk model:sdk_gphone64_x86_64 device:emu64xa transport_id:3
"""

SAMPLE_MISSING_MODEL = """List of devices attached
SERIALONLY	device usb:1 product:foo device:bar transport_id:4
"""


class ParseAdbDevicesLongTests(unittest.TestCase):
    def setUp(self):
        adb_devices.clear_device_cache()

    def test_no_devices(self):
        self.assertEqual(adb_devices.parse_devices_long_output(SAMPLE_NO_DEVICES), [])

    def test_unauthorized(self):
        rows = adb_devices.parse_devices_long_output(SAMPLE_UNAUTHORIZED)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].serial, "XYZ789")
        self.assertEqual(rows[0].state, "unauthorized")
        self.assertEqual(rows[0].transport_id, "2")

    def test_no_permissions(self):
        rows = adb_devices.parse_devices_long_output(SAMPLE_NO_PERMISSIONS)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].serial, "NO_PERM_DEV")
        self.assertEqual(rows[0].state, "no permissions")

    def test_offline(self):
        rows = adb_devices.parse_devices_long_output(SAMPLE_OFFLINE)
        self.assertEqual(rows[0].state, "offline")

    def test_several_devices_parses_model_and_device_fields(self):
        rows = adb_devices.parse_devices_long_output(SAMPLE_SEVERAL)
        self.assertEqual(len(rows), 3)
        by_serial = {r.serial: r for r in rows}
        self.assertEqual(by_serial["141a98fa"].model, "Mi_11")
        self.assertEqual(by_serial["141a98fa"].device_codename, "venus")
        self.assertEqual(by_serial["192.168.1.5:5555"].model, "Pixel_5")
        self.assertEqual(adb_devices.model_display_name(by_serial["141a98fa"].model), "Mi 11")

    def test_missing_model_row(self):
        rows = adb_devices.parse_devices_long_output(SAMPLE_MISSING_MODEL)
        self.assertEqual(rows[0].model, None)
        self.assertEqual(rows[0].device_codename, "bar")

    def test_ingest_populates_cache(self):
        adb_devices.ingest_devices_long_output(SAMPLE_SEVERAL)
        self.assertEqual(adb_devices.model_for_serial("141a98fa"), "Mi 11")
        self.assertIsNone(adb_devices.model_for_serial("SERIALONLY"))

    def test_benchmark_note_documents_single_listing_call(self):
        self.assertIn("adb devices -l", adb_devices.ADB_DEVICES_LISTING_BENCHMARK_NOTE)
        self.assertIn("getprop", adb_devices.ADB_DEVICES_LISTING_BENCHMARK_NOTE)

    def test_parse_many_lines_is_fast(self):
        """Sanity: parsing is in-process; cost is dominated by adb subprocesses, not this parser."""
        blob = SAMPLE_SEVERAL + "\n" + SAMPLE_SEVERAL * 40
        elapsed = timeit.timeit(
            lambda: adb_devices.parse_devices_long_output(blob),
            number=200,
        )
        self.assertLess(elapsed, 2.0, f"parser too slow: {elapsed:.3f}s for 200× ~80 lines")


class MenuListDevicesListingTests(unittest.TestCase):
    def setUp(self):
        adb_devices.clear_device_cache()

    def test_list_devices_skips_getprop_when_model_in_listing(self):
        import menu  # noqa: E402

        listing = """List of devices attached
ABC123	device model:Test_Phone device:test transport_id:1
"""
        with (
            patch("menu.adb_is_available", return_value=True),
            patch("menu._adb_exe", return_value="/fake/adb"),
            patch("menu.subprocess.check_output", return_value=listing) as mock_out,
        ):
            devices = menu.list_devices()
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["label"], "Test Phone (ABC123)")
        for call in mock_out.call_args_list:
            args = call[0][0]
            self.assertNotIn("getprop", args)

    def test_list_devices_falls_back_to_getprop_without_model_token(self):
        import menu  # noqa: E402

        listing = """List of devices attached
ABC123	device usb:1 transport_id:9
"""
        def fake_check_output(cmd, **kwargs):
            if cmd[-1] == "ro.product.model":
                return "Legacy Model\n"
            return listing

        with (
            patch("menu.adb_is_available", return_value=True),
            patch("menu._adb_exe", return_value="/fake/adb"),
            patch("menu.subprocess.check_output", side_effect=fake_check_output),
        ):
            devices = menu.list_devices()
        self.assertEqual(devices[0]["label"], "Legacy Model (ABC123)")


if __name__ == "__main__":
    unittest.main()
