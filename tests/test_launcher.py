"""Tests for the Windows batch launcher ``webp_to_png_launcher.bat``.

The launcher is exercised through the real ``cmd.exe`` so that quoting,
positional argument handling, cleanup flag composition, extra-argument
forwarding and exit-code propagation are all covered end to end.  The tests
only run on Windows and are skipped cleanly everywhere else.

Cleanup policy exercised here (v2.0.2): the Python default deletes converted
originals after a fully successful run.  The launcher passes no cleanup flag
for the default / ``delete`` modes, ``--keep`` for keep modes (and for
unrecognized modes, as a safety net), and ``--cleanup-converted`` for
``cleanup``.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image
except Exception:  # pragma: no cover - Pillow is needed to create fixtures
    Image = None

REPO_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = REPO_ROOT / "webp_to_png_launcher.bat"
CMD_EXE = shutil.which("cmd")

LAUNCHER_TESTS_AVAILABLE = (
    os.name == "nt"
    and CMD_EXE is not None
    and LAUNCHER.is_file()
    and Image is not None
)

DEFAULT_CLEANUP_ECHO = (
    "Cleanup mode: Delete converted originals after a fully successful run "
    "(default)"
)
KEEP_CLEANUP_ECHO = "Cleanup mode: Keep originals"
CLEANUP_ALL_ECHO = (
    "Cleanup mode: Delete converted originals even when other files fail"
)
UNKNOWN_CLEANUP_ECHO = (
    "Cleanup mode: Keep originals (unrecognized cleanup mode ignored)"
)


@unittest.skipUnless(
    LAUNCHER_TESTS_AVAILABLE,
    "Launcher tests need Windows, cmd.exe, and Pillow (for .webp fixtures).",
)
class LauncherTests(unittest.TestCase):
    """End-to-end tests for webp_to_png_launcher.bat."""

    def setUp(self):
        # The "launcher " prefix puts a space in every path used by the test.
        self._temporary = tempfile.TemporaryDirectory(prefix="webp2png launcher ")
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _write_webp(path, mode="RGBA"):
        color = (255, 0, 0, 255) if mode == "RGBA" else (255, 0, 0)
        image = Image.new(mode, (4, 4), color)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(str(path), format="WEBP", lossless=True)
        finally:
            image.close()

    def make_input(self, name="input folder", good=("good.webp",), corrupt=()):
        """Create an input folder with tiny valid .webp files and corrupt ones."""
        folder = self.base / name
        folder.mkdir(parents=True, exist_ok=True)
        for filename in good:
            self._write_webp(
                folder / filename,
                mode="RGBA" if filename == "good.webp" else "RGB",
            )
        for filename in corrupt:
            (folder / filename).write_bytes(b"this is not a valid webp file")
        return folder

    def run_launcher(self, *args):
        """Run the launcher via cmd.exe with NO_PAUSE=1.

        Every argument is wrapped in quotes.  The extra pair of outer quotes
        is the documented ``cmd.exe /c""...""`` form for a quoted executable
        plus quoted arguments.  Returns (returncode, stdout, stderr).
        """
        command = 'cmd.exe /c ""%s" %s"' % (
            LAUNCHER,
            " ".join('"%s"' % str(arg) for arg in args),
        )
        env = dict(os.environ)
        env["NO_PAUSE"] = "1"
        # Pin the interpreter to the one running this test suite. CI runners
        # can have a separate "py -3" installation without Pillow installed.
        env["WEBP2PNG_PYTHON"] = sys.executable
        completed = subprocess.run(
            command,
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=120,
        )
        return (
            completed.returncode,
            completed.stdout.decode("utf-8", errors="replace"),
            completed.stderr.decode("utf-8", errors="replace"),
        )

    def assert_exit_code(self, result, expected):
        code, stdout, stderr = result
        self.assertEqual(
            code,
            expected,
            msg=(
                "unexpected exit code\n--- stdout ---\n%s\n--- stderr ---\n%s"
                % (stdout, stderr)
            ),
        )

    # ------------------------------------------------------------------
    # Default cleanup mode (no cleanup flag)
    # ------------------------------------------------------------------
    def test_python_env_override_is_used(self):
        source = self.make_input("input python override")
        output = self.base / "output python override"

        code, stdout, stderr = self.run_launcher(source, output, "1")
        self.assertEqual(
            code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
        )
        self.assertIn('Python: "%s"' % sys.executable, stdout)
        self.assertTrue((output / "good.png").is_file())

    def test_default_mode_deletes_original_after_success(self):
        source = self.make_input()
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "1")
        self.assert_exit_code(result, 0)
        code, stdout, stderr = result

        self.assertTrue((output / "good.png").is_file())
        self.assertFalse((source / "good.webp").exists())
        self.assertIn("Output mode: custom folder", stdout)
        self.assertIn('Output folder: "%s"' % output, stdout)
        self.assertIn("Workers: 1", stdout)
        self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)
        self.assertNotIn("Progress update interval:", stdout)
        self.assertIn("Done.", stdout)
        self.assertNotIn("deprecated", (stdout + stderr).lower())

    def test_default_mode_keeps_originals_on_partial_failure(self):
        source = self.make_input(
            good=("good.webp",), corrupt=("bad.webp",)
        )
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "1")
        self.assert_exit_code(result, 1)
        code, stdout, stderr = result

        self.assertTrue((output / "good.png").is_file())
        self.assertFalse((output / "bad.png").exists())
        self.assertTrue((source / "good.webp").is_file())
        self.assertTrue((source / "bad.webp").is_file())
        self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)
        self.assertIn("Finished with exit code 1.", stdout)

    # ------------------------------------------------------------------
    # Keep modes (launcher passes --keep)
    # ------------------------------------------------------------------
    def test_keep_mode_values_keep_originals(self):
        for index, mode in enumerate(("keep", "KEEP", "1", "true")):
            with self.subTest(mode=mode):
                source = self.make_input("input keep %d" % index)
                output = self.base / ("output keep %d" % index)

                code, stdout, stderr = self.run_launcher(
                    source, output, "1", mode, "0"
                )
                self.assertEqual(
                    code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
                )
                self.assertTrue((output / "good.png").is_file())
                self.assertTrue((source / "good.webp").is_file())
                self.assertIn(KEEP_CLEANUP_ECHO, stdout)
                self.assertIn("Progress update interval: 0s", stdout)
                self.assertNotIn("deprecated", (stdout + stderr).lower())
                self.assertNotIn("Warning:", stdout + stderr)

    def test_keep_mode_keeps_originals_on_partial_failure(self):
        source = self.make_input(
            good=("good.webp",), corrupt=("bad.webp",)
        )
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "1", "keep", "0")
        self.assert_exit_code(result, 1)
        code, stdout, stderr = result

        self.assertTrue((output / "good.png").is_file())
        self.assertFalse((output / "bad.png").exists())
        self.assertTrue((source / "good.webp").is_file())
        self.assertTrue((source / "bad.webp").is_file())
        self.assertIn(KEEP_CLEANUP_ECHO, stdout)
        self.assertIn("Finished with exit code 1.", stdout)

    # ------------------------------------------------------------------
    # Delete modes (same default deletion, no cleanup flag)
    # ------------------------------------------------------------------
    def test_delete_modes_remove_converted_originals(self):
        for index, mode in enumerate(
            ("delete", "delete-originals", "Delete")
        ):
            with self.subTest(mode=mode):
                source = self.make_input("input delete %d" % index)
                output = self.base / ("output delete %d" % index)

                code, stdout, stderr = self.run_launcher(
                    source, output, "1", mode, "0"
                )
                self.assertEqual(
                    code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
                )
                self.assertTrue((output / "good.png").is_file())
                self.assertFalse((source / "good.webp").exists())
                self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)
                self.assertNotIn("Finished with exit code", stdout)
                self.assertNotIn("deprecated", (stdout + stderr).lower())

    def test_delete_modes_keep_originals_on_partial_failure(self):
        for index, mode in enumerate(("delete", "delete-originals")):
            with self.subTest(mode=mode):
                source = self.make_input(
                    "input delete partial %d" % index,
                    good=("good.webp",),
                    corrupt=("bad.webp",),
                )
                output = self.base / ("output delete partial %d" % index)

                code, stdout, stderr = self.run_launcher(
                    source, output, "1", mode, "0"
                )
                self.assertEqual(
                    code, 1, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
                )
                self.assertTrue((output / "good.png").is_file())
                self.assertFalse((output / "bad.png").exists())
                self.assertTrue((source / "good.webp").is_file())
                self.assertTrue((source / "bad.webp").is_file())
                self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)
                self.assertIn("Finished with exit code 1.", stdout)

    # ------------------------------------------------------------------
    # cleanup mode (launcher passes --cleanup-converted)
    # ------------------------------------------------------------------
    def test_cleanup_mode_removes_converted_originals_even_on_failure(self):
        source = self.make_input(
            good=("good.webp",), corrupt=("bad.webp",)
        )
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "1", "cleanup", "0")
        self.assert_exit_code(result, 1)
        code, stdout, stderr = result

        self.assertTrue((output / "good.png").is_file())
        self.assertFalse((output / "bad.png").exists())
        self.assertFalse((source / "good.webp").exists())
        self.assertTrue((source / "bad.webp").is_file())
        self.assertIn(CLEANUP_ALL_ECHO, stdout)
        self.assertIn("Finished with exit code 1.", stdout)

    # ------------------------------------------------------------------
    # Unknown cleanup mode (launcher passes --keep as a safety net)
    # ------------------------------------------------------------------
    def test_unknown_cleanup_mode_warns_and_keeps_originals(self):
        source = self.make_input()
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "1", "bogus-mode", "0")
        self.assert_exit_code(result, 0)
        code, stdout, stderr = result
        combined = stdout + stderr

        self.assertTrue((output / "good.png").is_file())
        self.assertTrue((source / "good.webp").is_file())
        self.assertIn(
            'Warning: unknown cleanup mode "bogus-mode"; original WebP files '
            "will be kept.",
            combined,
        )
        self.assertIn(UNKNOWN_CLEANUP_ECHO, stdout)
        self.assertNotIn("deprecated", combined.lower())

    # ------------------------------------------------------------------
    # Output modes
    # ------------------------------------------------------------------
    def test_outdir_mode_writes_to_sibling_output_folder(self):
        source = self.make_input("photo album")

        code, stdout, stderr = self.run_launcher(
            source, "outdir", "1", "keep", "0"
        )
        self.assertEqual(
            code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
        )

        sibling = self.base / "photo album_output"
        self.assertTrue((sibling / "good.png").is_file())
        self.assertTrue((source / "good.webp").is_file())
        self.assertIn(
            "Output mode: outdir (sibling _output folder)", stdout
        )
        self.assertNotIn("Output folder:", stdout)
        self.assertIn(KEEP_CLEANUP_ECHO, stdout)

    def test_in_place_output_mode(self):
        source = self.make_input("in place folder")

        # Omitted cleanup mode (4th arg) = default deletion after success.
        code, stdout, stderr = self.run_launcher(source, "", "1")
        self.assertEqual(
            code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
        )

        self.assertTrue((source / "good.png").is_file())
        self.assertFalse((source / "good.webp").exists())
        self.assertIn("Output mode: in-place", stdout)
        self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)

    # ------------------------------------------------------------------
    # Extra arguments and other positional values
    # ------------------------------------------------------------------
    def test_extra_arguments_are_forwarded(self):
        # --dry-run with the default cleanup mode: nothing written or removed.
        source = self.make_input("input dry run")
        output = self.base / "output folder"
        report = self.base / "re ports & more" / "report file.json"

        code, stdout, stderr = self.run_launcher(
            source, output, "1", "", "0",
            "--dry-run", "--report-json", report,
        )
        self.assertEqual(
            code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
        )
        self.assertFalse((output / "good.png").exists())
        self.assertTrue((source / "good.webp").is_file())
        self.assertTrue(report.is_file(), "report was not written to %s" % report)
        report_data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(report_data["counts"]["would_convert"], 1)
        self.assertIn("Dry run", stdout)
        self.assertIn(DEFAULT_CLEANUP_ECHO, stdout)

        # A real flag such as --optimize is composed with the delete mode.
        source_opt = self.make_input("input optimize")
        output_opt = self.base / "output optimize"

        code, stdout, stderr = self.run_launcher(
            source_opt, output_opt, "1", "delete", "0", "--optimize"
        )
        self.assertEqual(
            code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
        )
        self.assertTrue((output_opt / "good.png").is_file())
        self.assertFalse((source_opt / "good.webp").exists())

    def test_python_usage_error_exit_code_is_propagated(self):
        # --keep conflicts with --cleanup-converted; the Python parser exits
        # with 2 and the launcher must surface that exact code.
        source = self.make_input()
        output = self.base / "output folder"

        result = self.run_launcher(
            source, output, "1", "delete", "0",
            "--keep", "--cleanup-converted",
        )
        self.assert_exit_code(result, 2)
        code, stdout, stderr = result

        self.assertIn("Finished with exit code 2.", stdout)
        self.assertNotIn("Done.", stdout)
        self.assertIn("error:", stderr)
        self.assertFalse((output / "good.png").exists())
        self.assertTrue((source / "good.webp").is_file())

    def test_invalid_workers_value_is_ignored_with_warning(self):
        source = self.make_input()
        output = self.base / "output folder"

        result = self.run_launcher(source, output, "abc", "keep", "0")
        self.assert_exit_code(result, 0)
        code, stdout, stderr = result

        self.assertTrue((output / "good.png").is_file())
        self.assertTrue((source / "good.webp").is_file())
        self.assertIn(
            'Warning: ignoring invalid workers value "abc".', stdout
        )
        self.assertNotIn("Workers:", stdout)

    def test_help_flags_print_usage_without_processing(self):
        for flag in ("--help", "-h", "/?"):
            with self.subTest(flag=flag):
                code, stdout, stderr = self.run_launcher(flag)
                self.assertEqual(
                    code, 0, msg="stdout:\n%s\nstderr:\n%s" % (stdout, stderr)
                )
                self.assertIn("Usage:", stdout)
                self.assertIn("cleanup mode (case-insensitive):", stdout)
                self.assertIn(
                    "empty/delete - delete converted originals after a fully "
                    "successful run (default)",
                    stdout,
                )
                self.assertIn(
                    "keep/1/true  - keep original .webp files", stdout
                )
                self.assertIn(
                    "workers (0 = up to 8 workers, never more than the CPU count)",
                    stdout,
                )
                self.assertIn("WEBP2PNG_PYTHON", stdout)
                self.assertNotIn(
                    "Converting .webp files recursively...", stdout
                )


if __name__ == "__main__":
    unittest.main()
