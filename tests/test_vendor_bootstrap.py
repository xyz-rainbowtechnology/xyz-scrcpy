"""Unit tests for vendor_bootstrap (no network)."""

import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

_tests_dir = Path(__file__).resolve().parent
if str(_tests_dir) not in sys.path:
    sys.path.insert(0, str(_tests_dir))

import _paths  # noqa: E402, F401, I001

from xyz_scrcpy import vendor_bootstrap as vb  # noqa: E402, I001

_MOD = "xyz_scrcpy.vendor_bootstrap"
_ADB_MOD = "xyz_scrcpy.adb_resolve"


class VendorBootstrapTests(unittest.TestCase):
    def test_has_passwordless_sudo_false_without_sudo(self):
        with patch("shutil.which", return_value=None):
            self.assertFalse(vb._has_passwordless_sudo())

    def test_scrcpy_vendor_download_url_macos_intel(self):
        env = vb.EnvInfo("darwin", "x86_64", "brew", False)
        url = vb.scrcpy_vendor_download_url(env)
        self.assertIn("macos-x86_64", url or "")

    def test_scrcpy_vendor_download_url_macos_arm(self):
        env = vb.EnvInfo("darwin", "arm64", "brew", False)
        url = vb.scrcpy_vendor_download_url(env)
        self.assertIn("macos-aarch64", url or "")

    def test_detect_environment_linux_apt(self):
        def which(name):
            if name == "apt-get":
                return "/usr/bin/apt-get"
            return None

        with (
            patch("shutil.which", side_effect=which),
            patch("platform.system", return_value="Linux"),
        ):
            env = vb.detect_environment()
        self.assertEqual(env.package_manager, "apt")

    def test_verify_tools_resolved_vendor_adb(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vend = root / "vendor"
            vend.mkdir()
            name = "adb.exe" if os.name == "nt" else "adb"
            adb = vend / name
            adb.write_bytes(b"")
            adb.chmod(adb.stat().st_mode | 0o111)
            scrcpy = vend / ("scrcpy.exe" if os.name == "nt" else "scrcpy")
            scrcpy.write_bytes(b"")
            scrcpy.chmod(scrcpy.stat().st_mode | 0o111)
            (vend / "scrcpy-server").write_bytes(b"")
            with (
                patch(f"{_ADB_MOD}.shutil.which", return_value=None),
                patch.object(vb, "_adb_vendor_usable", return_value=True),
                patch.object(vb, "_scrcpy_vendor_usable", return_value=True),
            ):
                adb_ok, scrcpy_ok = vb.verify_tools_resolved(root)
            self.assertTrue(adb_ok)
            self.assertTrue(scrcpy_ok)

    def test_scrcpy_vendor_usable_rejects_stub_binary(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vend = vb.vendor_dir(root)
            vend.mkdir(parents=True)
            stub = vb.vendor_scrcpy_path(root)
            stub.write_bytes(b"not-scrcpy")
            _chmod = vb._chmod_executable
            _chmod(stub)
            (vend / "scrcpy-server").write_bytes(b"x")
            self.assertFalse(vb._scrcpy_vendor_usable(root))

    def test_extract_scrcpy_tar_replaces_broken_vendor_binary(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vend = vb.vendor_dir(root)
            vend.mkdir(parents=True)
            stub = vb.vendor_scrcpy_path(root)
            stub.write_bytes(b"broken")
            (vend / "scrcpy-server").write_bytes(b"old")
            bundle = root / "bundle"
            bundle.mkdir()
            name = "scrcpy.exe" if os.name == "nt" else "scrcpy"
            good_scrcpy = bundle / name
            good_scrcpy = bundle / ("scrcpy.exe" if os.name == "nt" else "scrcpy")
            good_scrcpy.write_bytes(b"#!/bin/sh\necho scrcpy 3.3.4\n")
            good_scrcpy.chmod(0o755)
            (bundle / "scrcpy-server").write_bytes(b"server")
            tar_path = root / "fake.tar.gz"
            tar_path.write_bytes(b"x")
            result = vb.ToolInstallResult()

            class FakeTar:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def extractall(self, dest, filter=None):
                    shutil.copytree(bundle, dest / "scrcpy-linux", dirs_exist_ok=True)

            with (
                patch(f"{_MOD}.tarfile.open", return_value=FakeTar()),
                patch.object(vb, "_scrcpy_vendor_usable", side_effect=[False, True]),
            ):
                ok = vb._extract_scrcpy_tar(tar_path, vend, result)
            self.assertTrue(ok)
            self.assertTrue(vb.vendor_scrcpy_path(root).read_bytes().startswith(b"#!"))

    def test_stage_vendor_download_skips_scrcpy_on_unsupported_cpu(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            env = vb.EnvInfo("linux", "armv7l", "none", False)
            result = vb.ToolInstallResult()
            urls: list[str] = []

            def fake_download(url: str, dest: Path) -> bool:
                urls.append(url)
                return False

            with (
                patch.object(vb, "verify_tools_resolved", return_value=(False, False)),
                patch.object(vb, "_scrcpy_vendor_usable", return_value=False),
                patch.object(vb, "_adb_vendor_usable", return_value=False),
                patch.object(vb, "_download_file", side_effect=fake_download),
            ):
                vb.stage_vendor_download(root, env, result)
            self.assertTrue(any("unsupported CPU" in a for a in result.attempts))
            self.assertFalse(any("scrcpy-linux" in u for u in urls))

    def test_corrupt_zip_logs_warn(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = root / "bad.zip"
            bad.write_bytes(b"not a zip")
            result = vb.ToolInstallResult()
            ok = vb._extract_platform_tools_zip(bad, vb.vendor_dir(root), result)
            self.assertFalse(ok)
            self.assertTrue(any("WARN" in line for line in result.attempts))

    def test_ensure_android_tools_skip_download_runs_manual_when_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "config").mkdir(parents=True)
            to_clear = {
                "ANDROID_SDK_ROOT": "",
                "ANDROID_HOME": "",
                "XYZ_ANDROID_PLATFORM_TOOLS": "",
                "LOCALAPPDATA": "",
            }
            with (
                patch(f"{_ADB_MOD}._platform_tools_candidates", return_value=[]),
                patch.object(vb, "stage_package_managers"),
                patch.object(vb, "print_manual_recovery") as mock_manual,
                patch(f"{_ADB_MOD}.shutil.which", return_value=None),
                patch.dict(os.environ, to_clear),
            ):
                result = vb.ensure_android_tools(root, "linux", skip_vendor_download=True)
            mock_manual.assert_called_once()
            self.assertFalse(result.adb_ok)
            self.assertIn("skipped", " ".join(result.attempts).lower())

    def test_zip_extract_platform_tools_minimal(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zpath = root / "pt.zip"
            name = "adb.exe" if os.name == "nt" else "adb"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr(f"platform-tools/{name}", b"#!/bin/sh\necho adb\n")
            adb_name = "adb.exe" if os.name == "nt" else "adb"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr(f"platform-tools/{adb_name}", b"#!/bin/sh\necho adb\n")
            result = vb.ToolInstallResult()
            self.assertTrue(vb._extract_platform_tools_zip(zpath, vb.vendor_dir(root), result))
            self.assertTrue(vb.vendor_adb_path(root).is_file())


class ScrcpyVersionProbeTests(unittest.TestCase):
    def test_parse_scrcpy_version_text_common_formats(self):
        cases = (
            ("scrcpy 3.3.4\n", "scrcpy 3.3.4"),
            ("scrcpy version 2.4\n", "scrcpy 2.4"),
            ("\nscrcpy 1.24 <https://github.com/Genymobile/scrcpy>\n", "scrcpy 1.24"),
            ("scrcpy.exe 3.0\n", "scrcpy 3.0"),
        )
        for raw, expected in cases:
            self.assertEqual(vb._parse_scrcpy_version_text(raw), expected)

    def test_parse_scrcpy_version_text_empty(self):
        self.assertIsNone(vb._parse_scrcpy_version_text(""))
        self.assertIsNone(vb._parse_scrcpy_version_text("no tool here"))

    def test_probe_scrcpy_version_merges_stderr(self):
        with patch(f"{_MOD}.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout="",
                stderr="scrcpy 3.3.4\n",
                returncode=0,
            )
            self.assertEqual(vb.probe_scrcpy_version("/usr/bin/scrcpy"), "scrcpy 3.3.4")

    def test_probe_scrcpy_version_nonzero_exit_still_parses(self):
        with patch(f"{_MOD}.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout="scrcpy 2.0\n",
                stderr="",
                returncode=1,
            )
            self.assertEqual(vb.probe_scrcpy_version("scrcpy"), "scrcpy 2.0")

    def test_describe_scrcpy_for_diagnostics_vendor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vend = vb.vendor_dir(root)
            vend.mkdir(parents=True)
            scrcpy = vb.vendor_scrcpy_path(root)
            scrcpy.write_bytes(b"stub")
            scrcpy.chmod(0o755)
            (vend / "scrcpy-server").write_bytes(b"x")
            with (
                patch.object(vb, "_scrcpy_vendor_usable", return_value=True),
                patch.object(vb, "probe_scrcpy_version", return_value="scrcpy 3.3.4"),
            ):
                info = vb.describe_scrcpy_for_diagnostics(root)
            self.assertEqual(info, "scrcpy 3.3.4 (vendor/scrcpy)")

    def test_describe_scrcpy_for_diagnostics_not_found(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch.object(vb, "resolve_scrcpy_executable", return_value=("scrcpy", "not_found")):
                self.assertEqual(vb.describe_scrcpy_for_diagnostics(root), "scrcpy not found")


if __name__ == "__main__":
    unittest.main()