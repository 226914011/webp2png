import contextlib
import datetime
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from unittest import mock

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from webp2png.cleanup import (
    CleanupFailure,
    CleanupResult,
    cleanup_originals,
    determine_cleanup_mode,
    remove_empty_ancestors,
)
from webp2png.cli import main as cli_main
from webp2png.converter import (
    AUTO_PROCESSES_MIN_JOBS,
    AUTO_PROCESSES_MIN_SOURCE_BYTES,
    AUTO_SMALL_BATCH_JOBS,
    AUTO_SMALL_BATCH_MAX_THREADS,
    DEFAULT_MAX_WORKERS,
    cap_workers_for_auto_threads,
    choose_executor,
    convert_file,
    resolve_worker_count,
    sum_source_bytes,
)
from webp2png.progress import ProgressReporter, format_eta, progress_text

SCRIPT = REPO_ROOT / "webp_to_png_batch.py"


def make_webp(path, mode="RGB", color=(10, 20, 30), size=(8, 8)):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(mode, size, color)
    try:
        img.save(str(path), format="WEBP", lossless=True)
    finally:
        img.close()


def make_animated_webp(path, frames=3, size=(8, 8)):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    images = [
        Image.new("RGB", size, (i * 60 % 256, 40, 80)) for i in range(frames)
    ]
    try:
        images[0].save(
            str(path),
            format="WEBP",
            save_all=True,
            append_images=images[1:],
            duration=100,
            loop=0,
        )
    finally:
        for image in images:
            image.close()
    with Image.open(str(path)) as check:
        return getattr(check, "n_frames", 1)


def run_cli(*args):
    command = [sys.executable, str(SCRIPT)] + [str(arg) for arg in args]
    return subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def run_cli_bytes(*args):
    command = [sys.executable, str(SCRIPT)] + [str(arg) for arg in args]
    return subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class CliTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="webp2png_test_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), ignore_errors=True)

    def call_main(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
            stderr
        ):
            code = cli_main([str(arg) for arg in argv])
        return code, stdout.getvalue(), stderr.getvalue()


class ConverterTests(CliTestBase):
    def test_in_place_conversion_preserves_mode_and_cleans_up(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp", "RGB", (10, 20, 30))
        make_webp(root / "sub" / "b.webp", "RGBA", (10, 20, 30, 128))

        result = run_cli(
            root,
            "-r",
            "--workers",
            "2",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with Image.open(str(root / "a.png")) as img:
            self.assertEqual(img.mode, "RGB")
        with Image.open(str(root / "sub" / "b.png")) as img:
            self.assertEqual(img.mode, "RGBA")
            self.assertEqual(img.getpixel((0, 0))[3], 128)
        self.assertFalse((root / "a.webp").exists())
        self.assertFalse((root / "sub" / "b.webp").exists())
        self.assertTrue((root / "sub" / "b.png").exists())
        self.assertTrue((root / "sub").is_dir())
        self.assertTrue(root.is_dir())
        self.assertIn("converted=2", result.stdout)
        self.assertIn("removed_webp=2", result.stdout)

    def test_default_removes_originals_after_success(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(
            root, "-r", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        self.assertIn("converted=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)
        self.assertNotIn("Originals kept by default", result.stdout)
        self.assertNotIn("WARNING: --delete-originals", result.stderr)

    def test_skipped_source_is_not_removed(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")
        (root / "a.png").write_bytes(b"existing")

        result = run_cli(
            root,
            "-r",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertEqual((root / "a.png").read_bytes(), b"existing")
        self.assertFalse((root / "b.webp").exists())
        self.assertTrue((root / "b.png").exists())
        self.assertIn("skipped=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)

    def test_keep_preserves_originals_without_warning(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(
            root, "-r", "--workers", "1", "--keep", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        self.assertIn(
            "Original sources kept because --keep was provided.", result.stdout
        )
        self.assertNotIn("deprecated", (result.stdout + result.stderr).lower())
        self.assertNotIn("WARNING", result.stderr)

    def test_keep_conflicts_with_cleanup_flags(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        for flags in (
            ("--keep", "--delete-originals"),
            ("--keep", "--cleanup-converted"),
        ):
            with self.subTest(flags=flags):
                result = run_cli(source, "--workers", "1", *flags)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--keep", result.stderr)
                self.assertTrue(source.exists())
                self.assertFalse((self.tmp / "one.png").exists())

    def test_cleanup_converted_works_standalone(self):
        source = self.tmp / "one.webp"
        make_webp(source)

        result = run_cli(
            source,
            "--workers",
            "1",
            "--cleanup-converted",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(source.exists())
        self.assertTrue((self.tmp / "one.png").exists())
        self.assertIn("converted=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)

    def test_outdir_mode(self):
        root = self.tmp / "images"
        make_webp(root / "nested" / "a.webp")

        result = run_cli(
            root,
            "-r",
            "--outdir",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        output = self.tmp / "images_output" / "nested" / "a.png"
        self.assertTrue(output.exists())
        self.assertFalse((root / "nested" / "a.webp").exists())
        self.assertFalse((root / "nested").exists())
        self.assertTrue(root.is_dir())
        self.assertIn("removed_webp=1", result.stdout)
        self.assertIn("removed_empty_dirs=1", result.stdout)

    def test_dry_run_makes_no_changes(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(
            root, "-r", "--dry-run", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertIn("Dry run", result.stdout)
        self.assertIn("DRY-RUN:", result.stdout)
        self.assertIn("Dry run: original source removal skipped.", result.stdout)
        self.assertNotIn("removed_webp", result.stdout)

    def test_dry_run_with_delete_originals_removes_nothing(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(
            root,
            "-r",
            "--dry-run",
            "--delete-originals",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertIn("Dry run: 1 file(s) would be converted.", result.stdout)
        self.assertIn("original source removal skipped", result.stdout)
        self.assertNotIn("removed_webp", result.stdout)
        self.assertIn(
            "WARNING: --delete-originals is deprecated; originals are removed "
            "by default.",
            result.stderr,
        )

    def test_failure_keeps_all_sources(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")

        result = run_cli(
            root, "-r", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.png").exists())
        self.assertFalse((root / "bad.png").exists())
        self.assertTrue((root / "good.webp").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertIn("failed=1", result.stdout)
        self.assertIn(
            "Original sources not removed because conversion had failures.",
            result.stdout,
        )
        self.assertIn("FAIL:", result.stderr)
        self.assertIn("Failed conversions (1):", result.stderr)
        self.assertIn("bad.webp", result.stderr)

    def test_delete_originals_failure_keeps_originals_and_warns(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")

        result = run_cli(
            root,
            "-r",
            "--delete-originals",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.png").exists())
        self.assertTrue((root / "good.webp").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertIn("not removed because conversion had failures", result.stdout)
        self.assertNotIn("removed_webp", result.stdout)
        self.assertIn(
            "WARNING: --delete-originals is deprecated; originals are removed "
            "by default.",
            result.stderr,
        )

    def test_cleanup_converted_removes_success_on_partial_failure(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")
        make_webp(root / "skip.webp")
        (root / "skip.png").write_bytes(b"existing")

        result = run_cli(
            root,
            "-r",
            "--cleanup-converted",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.png").exists())
        self.assertFalse((root / "good.webp").exists())
        self.assertFalse((root / "bad.png").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertTrue((root / "skip.webp").exists())
        self.assertEqual((root / "skip.png").read_bytes(), b"existing")
        self.assertIn("skipped=1", result.stdout)
        self.assertIn("failed=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)
        self.assertIn("removed_empty_dirs=0", result.stdout)
        self.assertIn("Failed conversions (1):", result.stderr)
        self.assertIn("bad.webp", result.stderr)

    def test_delete_originals_success_deletes_and_warns_even_with_quiet(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(
            root,
            "-r",
            "--delete-originals",
            "-q",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        self.assertIn("removed_webp=1", result.stdout)
        self.assertIn(
            "WARNING: --delete-originals is deprecated; originals are removed "
            "by default.",
            result.stderr,
        )

    def test_delete_originals_with_cleanup_converted_is_allowed(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")

        result = run_cli(
            root,
            "-r",
            "--delete-originals",
            "--cleanup-converted",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse((root / "good.webp").exists())
        self.assertTrue((root / "good.png").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertIn("removed_webp=1", result.stdout)
        self.assertIn(
            "WARNING: --delete-originals is deprecated; originals are removed "
            "by default.",
            result.stderr,
        )

    def test_all_skipped_prints_no_converted_sources_message(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        (root / "a.png").write_bytes(b"existing")

        result = run_cli(
            root, "-r", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertEqual((root / "a.png").read_bytes(), b"existing")
        self.assertIn("skipped=1", result.stdout)
        self.assertIn("No converted source files to remove.", result.stdout)
        self.assertNotIn("removed_webp", result.stdout)

    def test_single_file_default_output_removes_source(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        target = self.tmp / "out" / "result.png"

        result = run_cli(
            source,
            "-o",
            target,
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(target.exists())
        self.assertFalse(source.exists())
        self.assertIn("converted=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)

    def test_quiet_suppresses_status_but_keeps_summary(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")
        (root / "b.png").write_bytes(b"existing")

        result = run_cli(
            root, "-r", "--quiet", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.png").exists())
        self.assertFalse((root / "a.webp").exists())
        self.assertTrue((root / "b.webp").exists())
        self.assertEqual((root / "b.png").read_bytes(), b"existing")
        self.assertIn(
            "Done. converted=1, skipped=1, failed=0", result.stdout
        )
        self.assertNotIn("OK:", result.stdout)
        self.assertNotIn("SKIP", result.stdout)
        self.assertNotIn("DRY-RUN", result.stdout)
        self.assertNotIn(" f/s", result.stdout)
        self.assertNotIn("\r", result.stdout)
        self.assertIn("Source cleanup result", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)
        self.assertNotIn("Originals kept by default", result.stdout)

    def test_quiet_failure_goes_to_stderr(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")

        result = run_cli(root, "-r", "-q", "--workers", "1")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.png").exists())
        self.assertTrue((root / "good.webp").exists())
        self.assertIn("failed=1", result.stdout)
        self.assertNotIn("OK:", result.stdout)
        self.assertNotIn("OK:", result.stderr)
        self.assertNotIn("FAIL:", result.stdout)
        self.assertIn("FAIL:", result.stderr)
        self.assertIn("Failed conversions (1):", result.stderr)
        self.assertIn("bad.webp", result.stderr)

    def test_quiet_dry_run_hides_dry_run_status_lines(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(root, "-r", "-q", "--dry-run", "--workers", "1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertIn("Dry run: 1 file(s) would be converted.", result.stdout)
        self.assertNotIn("DRY-RUN", result.stdout)
        self.assertNotIn("DRY-RUN", result.stderr)
        self.assertNotIn("OK:", result.stdout)
        self.assertNotIn("SKIP", result.stdout)
        self.assertNotIn("\r", result.stdout)
        self.assertIn("Dry run: original source removal skipped.", result.stdout)

    def test_non_tty_output_has_no_carriage_returns(self):
        root = self.tmp / "images"
        for name in ("a", "b", "c"):
            make_webp(root / (name + ".webp"))

        result = run_cli(
            root,
            "-r",
            "--workers",
            "2",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("\r", result.stdout)
        self.assertNotIn("\r", result.stderr)
        self.assertIn("converted=3", result.stdout)
        self.assertIn("OK:", result.stdout)

    def test_non_tty_raw_output_has_no_carriage_return_bytes(self):
        root = self.tmp / "images_raw"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")

        result = run_cli_bytes(
            root, "-r", "--workers", "2", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(b"\r", result.stdout)
        self.assertNotIn(b"\r", result.stderr)
        self.assertIn(b"converted=2", result.stdout)

    def test_executor_threads_and_processes(self):
        for mode in ("threads", "processes"):
            with self.subTest(executor=mode):
                root = self.tmp / ("images_" + mode)
                make_webp(root / "a.webp")
                make_webp(root / "b.webp")

                result = run_cli(
                    root,
                    "-r",
                    "--executor",
                    mode,
                    "--workers",
                    "2",
                    "--progress-interval",
                    "0",
                )

                self.assertEqual(
                    result.returncode, 0, result.stdout + result.stderr
                )
                self.assertTrue((root / "a.png").exists())
                self.assertTrue((root / "b.png").exists())
                self.assertFalse((root / "a.webp").exists())
                self.assertFalse((root / "b.webp").exists())
                self.assertIn("converted=2", result.stdout)

    def test_invalid_executor_is_rejected(self):
        source = self.tmp / "one.webp"
        make_webp(source)

        result = run_cli(source, "--executor", "bogus", "--workers", "1")

        self.assertEqual(result.returncode, 2)
        self.assertIn("--executor", result.stderr)
        self.assertIn("invalid choice", result.stderr)

    def test_version_flag(self):
        result = run_cli("--version")

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "webp_to_png_batch.py 2.0.1\n")

    def test_help_documents_cli_options(self):
        result = run_cli("--help")

        self.assertEqual(result.returncode, 0)
        for token in (
            "--output",
            "--recursive",
            "--overwrite",
            "--dry-run",
            "--optimize",
            "--compress-level",
            "--workers",
            "--outdir",
            "--keep",
            "--progress-interval",
            "--delete-originals",
            "--cleanup-converted",
            "--executor",
            "--quiet",
            "--report-json",
            "--version",
            "threads",
            "processes",
            "auto",
            "deprecated",
            "removed by default",
            "Pass --keep to keep original sources.",
        ):
            self.assertIn(token, result.stdout)
        self.assertNotIn("kept by default", result.stdout)
        self.assertNotIn("requires --delete-originals", result.stdout)

    def test_help_wording_for_workers_executor_and_outdir(self):
        result = run_cli("--help")
        text = " ".join(result.stdout.split())

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "0 (default) uses up to 8 workers, never more than the CPU count.",
            text,
        )
        self.assertIn(
            "'auto' picks threads for small batches and processes for large "
            "batches (48 or more pending jobs or at least 15 MiB of source "
            "images). Default: auto",
            text,
        )
        self.assertIn(
            "Write converted PNG files to a sibling folder named "
            "<input folder>_output (or <stem>_output for a single file).",
            text,
        )

    def test_help_cleanup_policy_wording(self):
        result = run_cli("--help")
        text = " ".join(result.stdout.split())

        self.assertEqual(result.returncode, 0)
        self.assertNotIn("requires --delete-originals", text)
        self.assertNotIn("kept by default", text)
        self.assertNotIn("--keep is deprecated", text)
        self.assertIn(
            "Originals are removed by default after a fully successful run.",
            text,
        )
        self.assertIn("Pass --keep to keep original sources.", text)
        self.assertIn(
            "--cleanup-converted removes successfully converted sources even "
            "when other files fail.",
            text,
        )
        self.assertIn(
            "--delete-originals is deprecated because originals are deleted "
            "by default.",
            text,
        )
        self.assertIn(
            "Keep original .webp sources instead of removing them after "
            "conversion.",
            text,
        )
        self.assertIn(
            "Accepted for backward compatibility as a no-op", text
        )

    def test_report_json_with_failure_and_converted_cleanup(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        make_webp(root / "skip.webp")
        (root / "skip.png").write_bytes(b"existing")
        (root / "bad.webp").write_bytes(b"not a webp file")
        report_path = self.tmp / "reports" / "nested" / "run.json"

        result = run_cli(
            root,
            "-r",
            "--cleanup-converted",
            "--workers",
            "1",
            "--executor",
            "threads",
            "--report-json",
            report_path,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(report_path.exists())
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["version"], "2.0.1")
        for key in ("started_at", "finished_at"):
            parsed = datetime.datetime.fromisoformat(report[key])
            self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(report["input"], str(root))
        self.assertIsNone(report["output"])
        self.assertEqual(
            report["options"],
            {
                "recursive": True,
                "overwrite": False,
                "dry_run": False,
                "optimize": False,
                "compress_level": 6,
                "workers": 1,
                "executor": "threads",
            },
        )
        self.assertEqual(
            report["counts"],
            {
                "total": 3,
                "converted": 1,
                "skipped": 1,
                "failed": 1,
                "would_convert": 0,
            },
        )
        self.assertEqual(
            report["converted"],
            [
                {
                    "source": str(root / "good.webp"),
                    "target": str(root / "good.png"),
                }
            ],
        )
        self.assertEqual(
            report["skipped"],
            [
                {
                    "source": str(root / "skip.webp"),
                    "target": str(root / "skip.png"),
                }
            ],
        )
        self.assertEqual(report["dry_run"], [])
        self.assertEqual(len(report["failed"]), 1)
        failure = report["failed"][0]
        self.assertEqual(failure["source"], str(root / "bad.webp"))
        self.assertEqual(failure["target"], str(root / "bad.png"))
        self.assertTrue(failure["error"])
        self.assertEqual(report["cleanup"]["mode"], "converted-only")
        self.assertEqual(
            report["cleanup"]["removed_sources"], [str(root / "good.webp")]
        )
        self.assertEqual(report["cleanup"]["removed_empty_dirs"], 0)
        self.assertEqual(report["cleanup"]["failed"], [])
        self.assertFalse((root / "good.webp").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertTrue((root / "skip.webp").exists())
        self.assertEqual((root / "skip.png").read_bytes(), b"existing")

    def test_report_json_dry_run_mode_and_output(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")
        derived = self.tmp / "images_output"
        derived.mkdir()
        (derived / "b.png").write_bytes(b"existing")
        report_path = self.tmp / "report_dry.json"

        result = run_cli(
            root,
            "-r",
            "--dry-run",
            "--outdir",
            "--delete-originals",
            "--cleanup-converted",
            "--workers",
            "1",
            "--report-json",
            report_path,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "b.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertFalse((root / "b.png").exists())
        self.assertFalse((derived / "a.png").exists())
        self.assertEqual((derived / "b.png").read_bytes(), b"existing")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["version"], "2.0.1")
        self.assertEqual(report["output"], str(derived))
        self.assertTrue(report["options"]["dry_run"])
        self.assertEqual(
            report["counts"],
            {
                "total": 2,
                "converted": 0,
                "skipped": 1,
                "failed": 0,
                "would_convert": 1,
            },
        )
        self.assertEqual(report["converted"], [])
        self.assertEqual(
            report["skipped"],
            [
                {
                    "source": str(root / "b.webp"),
                    "target": str(derived / "b.png"),
                }
            ],
        )
        self.assertEqual(
            report["dry_run"],
            [
                {
                    "source": str(root / "a.webp"),
                    "target": str(derived / "a.png"),
                }
            ],
        )
        self.assertEqual(report["failed"], [])
        self.assertEqual(
            report["cleanup"],
            {
                "mode": "none",
                "removed_sources": [],
                "removed_empty_dirs": 0,
                "failed": [],
            },
        )
        self.assertIn(
            "WARNING: --delete-originals is deprecated; originals are removed "
            "by default.",
            result.stderr,
        )

    def test_report_json_on_success_cleanup_mode(self):
        root = self.tmp / "images"
        make_webp(root / "nested" / "a.webp")
        report_path = self.tmp / "run.json"

        result = run_cli(
            root,
            "-r",
            "--workers",
            "1",
            "--report-json",
            report_path,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["version"], "2.0.1")
        self.assertEqual(report["cleanup"]["mode"], "on-success")
        self.assertEqual(
            report["cleanup"]["removed_sources"],
            [str(root / "nested" / "a.webp")],
        )
        self.assertEqual(report["cleanup"]["removed_empty_dirs"], 0)
        self.assertEqual(report["cleanup"]["failed"], [])
        self.assertFalse((root / "nested" / "a.webp").exists())
        self.assertTrue((root / "nested" / "a.png").exists())
        self.assertTrue(root.is_dir())

    def test_report_json_keep_mode_none(self):
        root = self.tmp / "images_keep"
        make_webp(root / "a.webp")
        report_path = self.tmp / "run_keep.json"

        result = run_cli(
            root,
            "-r",
            "--keep",
            "--workers",
            "1",
            "--report-json",
            report_path,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["version"], "2.0.1")
        self.assertEqual(
            report["cleanup"],
            {
                "mode": "none",
                "removed_sources": [],
                "removed_empty_dirs": 0,
                "failed": [],
            },
        )

    def test_report_json_default_failure_mode_on_success(self):
        root = self.tmp / "images_fail"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")
        report_path = self.tmp / "run_fail.json"

        result = run_cli(
            root,
            "-r",
            "--workers",
            "1",
            "--report-json",
            report_path,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.webp").exists())
        self.assertTrue((root / "bad.webp").exists())
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["version"], "2.0.1")
        self.assertEqual(report["cleanup"]["mode"], "on-success")
        self.assertEqual(report["cleanup"]["removed_sources"], [])
        self.assertEqual(report["cleanup"]["removed_empty_dirs"], 0)
        self.assertEqual(report["cleanup"]["failed"], [])

    def test_report_json_write_failure_exit_code_1(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        target = self.tmp / "out.png"
        report_dir = self.tmp / "report_dir"
        report_dir.mkdir()

        result = run_cli(
            source,
            "-o",
            target,
            "--workers",
            "1",
            "--report-json",
            report_dir,
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(target.exists())
        self.assertIn("Failed to write JSON report", result.stderr)
        self.assertIn(str(report_dir), result.stderr)
        self.assertEqual(list(self.tmp.glob("report_dir.*.tmp")), [])

    def test_destination_directory_collision_fails(self):
        for overwrite in (False, True):
            with self.subTest(overwrite=overwrite):
                root = self.tmp / ("images_dir_%s" % overwrite)
                make_webp(root / "a.webp")
                (root / "a.png").mkdir(parents=True, exist_ok=True)
                args = [
                    root,
                    "-r",
                    "--workers",
                    "1",
                    "--progress-interval",
                    "0",
                ]
                if overwrite:
                    args.append("--overwrite")

                result = run_cli(*args)

                self.assertEqual(
                    result.returncode, 1, result.stdout + result.stderr
                )
                self.assertIn("destination is a directory", result.stderr)
                self.assertIn(str(root / "a.png"), result.stderr)
                self.assertTrue((root / "a.png").is_dir())
                self.assertTrue((root / "a.webp").exists())
                self.assertNotIn("SKIP (exists)", result.stdout)
                self.assertIn("failed=1", result.stdout)

    def test_folder_input_with_output_file_exits_2(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        out_file = self.tmp / "out.png"
        out_file.write_bytes(b"occupied")

        result = run_cli(root, "-o", out_file, "--workers", "1")

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("not a directory", result.stderr)
        self.assertIn(str(out_file), result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertEqual(out_file.read_bytes(), b"occupied")

    def test_single_file_output_png_directory_exits_2(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        output_dir = self.tmp / "existing.png"
        output_dir.mkdir()

        result = run_cli(source, "-o", output_dir, "--workers", "1")

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("directory", result.stderr)
        self.assertTrue(source.exists())
        self.assertTrue(output_dir.is_dir())
        self.assertFalse((self.tmp / "one.png").exists())

    def test_animated_webp_warning_and_single_frame_output(self):
        root = self.tmp / "images"
        source = root / "anim.webp"
        try:
            n_frames = make_animated_webp(source)
        except Exception as exc:  # pragma: no cover - depends on libwebp build
            self.skipTest(
                "Cannot create an animated WebP with this Pillow/libwebp "
                "build: {0}".format(exc)
            )
        if n_frames <= 1:  # pragma: no cover - depends on libwebp build
            self.skipTest("This Pillow/libwebp build cannot save animations.")

        result = run_cli(
            root, "-r", "-q", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("WARNING:", result.stderr)
        self.assertIn("animated WebP", result.stderr)
        self.assertIn("({0} frames)".format(n_frames), result.stderr)
        self.assertIn("only the first frame was converted", result.stderr)
        self.assertEqual(result.stderr.count("animated WebP"), 1)
        self.assertNotIn("OK:", result.stdout)
        self.assertIn("converted=1", result.stdout)
        output = root / "anim.png"
        self.assertTrue(output.exists())
        with Image.open(str(output)) as img:
            self.assertEqual(getattr(img, "n_frames", 1), 1)

    def test_unicode_filename_converts(self):
        root = self.tmp / "unicode"
        name = "測試😀.webp"
        make_webp(root / name)
        output = root / "測試😀.png"

        result = run_cli(
            root,
            "-r",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(output.exists())
        self.assertFalse((root / name).exists())
        self.assertIn("converted=1", result.stdout)
        self.assertNotIn("UnicodeEncodeError", result.stderr)

    def test_exif_orientation_transposed_via_convert_file(self):
        source = self.tmp / "oriented.jpg"
        target = self.tmp / "out" / "oriented.png"
        img = Image.new("RGB", (12, 8), (200, 30, 40))
        exif = Image.Exif()
        exif[0x0112] = 6
        try:
            img.save(str(source), format="JPEG", exif=exif.tobytes())
        except Exception as exc:  # pragma: no cover - depends on Pillow build
            self.skipTest(
                "Pillow cannot write JPEG EXIF orientation: {0}".format(exc)
            )
        finally:
            img.close()
        with Image.open(str(source)) as check:
            if check.getexif().get(0x0112) != 6:  # pragma: no cover
                self.skipTest("Pillow did not persist EXIF orientation.")

        warning = convert_file(source, target, optimize=False, compress_level=6)

        self.assertIsNone(warning)
        self.assertTrue(target.exists())
        with Image.open(str(target)) as out:
            self.assertEqual(out.size, (8, 12))
            self.assertEqual(out.mode, "RGB")

    def test_missing_input_exits_2(self):
        result = run_cli(self.tmp / "missing.webp")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Input not found", result.stdout)

    def test_keyboard_interrupt_during_conversion_keeps_original_message(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        report = self.tmp / "report.json"

        with mock.patch(
            "webp2png.cli.run_conversion", side_effect=KeyboardInterrupt
        ):
            code, stdout, stderr = self.call_main(
                [
                    root,
                    "--workers",
                    "1",
                    "--report-json",
                    report,
                    "--progress-interval",
                    "0",
                ]
            )

        self.assertEqual(code, 130)
        self.assertIn(
            "Interrupted. No original source files were removed.", stdout
        )
        self.assertNotIn(
            "Interrupted. Cleanup or report writing may be incomplete.", stdout
        )
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse(report.exists())

    def test_keyboard_interrupt_during_cleanup_returns_130(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        report = self.tmp / "report_cleanup_interrupt.json"

        with mock.patch(
            "webp2png.cli.cleanup_originals", side_effect=KeyboardInterrupt
        ):
            code, stdout, stderr = self.call_main(
                [
                    root,
                    "--workers",
                    "1",
                    "--report-json",
                    report,
                    "--progress-interval",
                    "0",
                ]
            )

        self.assertEqual(code, 130)
        self.assertIn(
            "Interrupted. Cleanup or report writing may be incomplete.", stdout
        )
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        self.assertFalse(report.exists())

    def test_keyboard_interrupt_during_cleanup_reporting_returns_130(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        report = self.tmp / "report_print_interrupt.json"

        with mock.patch(
            "webp2png.cli.print_cleanup_result", side_effect=KeyboardInterrupt
        ):
            code, stdout, stderr = self.call_main(
                [
                    root,
                    "--workers",
                    "1",
                    "--keep",
                    "--report-json",
                    report,
                    "--progress-interval",
                    "0",
                ]
            )

        self.assertEqual(code, 130)
        self.assertIn(
            "Interrupted. Cleanup or report writing may be incomplete.", stdout
        )
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())
        self.assertFalse(report.exists())

    def test_keyboard_interrupt_during_report_building_or_write_returns_130(self):
        for patch_target in (
            "webp2png.cli.build_report",
            "webp2png.cli.write_report",
        ):
            with self.subTest(target=patch_target):
                name = patch_target.rsplit(".", 1)[-1]
                root = self.tmp / ("images_" + name)
                make_webp(root / "a.webp")
                report = self.tmp / ("report_%s.json" % name)

                with mock.patch(patch_target, side_effect=KeyboardInterrupt):
                    code, stdout, stderr = self.call_main(
                        [
                            root,
                            "--workers",
                            "1",
                            "--report-json",
                            report,
                            "--progress-interval",
                            "0",
                        ]
                    )

                self.assertEqual(code, 130)
                self.assertIn(
                    "Interrupted. Cleanup or report writing may be incomplete.",
                    stdout,
                )
                self.assertTrue((root / "a.png").exists())
                self.assertFalse(report.exists())

    def test_no_webp_files_with_invalid_output_exits_2_without_report(self):
        folder = self.tmp / "only_png"
        folder.mkdir()
        (folder / "a.png").write_bytes(b"png")
        out_file = self.tmp / "existing_output.png"
        out_file.write_bytes(b"occupied")
        report = self.tmp / "report.json"

        result = run_cli(folder, "-o", out_file, "--report-json", report)

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("not a directory", result.stderr)
        self.assertIn(str(out_file), result.stderr)
        self.assertNotIn("No .webp files found.", result.stdout)
        self.assertFalse(report.exists())
        self.assertEqual(out_file.read_bytes(), b"occupied")

    def test_no_webp_files_with_valid_output_exits_0_without_report(self):
        folder = self.tmp / "only_png_valid"
        folder.mkdir()
        (folder / "a.png").write_bytes(b"png")
        report = self.tmp / "report_no_webp.json"

        result = run_cli(folder, "-r", "--report-json", report)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("No .webp files found.", result.stdout)
        self.assertFalse(report.exists())

    def test_output_validation_without_webp_files_single_and_outdir(self):
        single_png = self.tmp / "just.png"
        single_png.write_bytes(b"png")
        output_dir = self.tmp / "taken.png"
        output_dir.mkdir()
        report1 = self.tmp / "report_single.json"

        result = run_cli(single_png, "-o", output_dir, "--report-json", report1)

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("directory", result.stderr)
        self.assertFalse(report1.exists())

        folder = self.tmp / "album"
        folder.mkdir()
        (folder / "x.png").write_bytes(b"png")
        derived = self.tmp / "album_output"
        derived.write_bytes(b"occupied")
        report2 = self.tmp / "report_outdir.json"

        result = run_cli(folder, "--outdir", "--report-json", report2)

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("not a directory", result.stderr)
        self.assertIn(str(derived), result.stderr)
        self.assertFalse(report2.exists())
        self.assertEqual(derived.read_bytes(), b"occupied")

    def test_overwrite_replaces_existing_png_and_respects_keep(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp", "RGBA", (255, 0, 0, 128))
        (root / "a.png").write_bytes(b"old data")

        result = run_cli(
            root, "-r", "--overwrite", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "a.webp").exists())
        self.assertNotEqual((root / "a.png").read_bytes(), b"old data")
        with Image.open(str(root / "a.png")) as img:
            self.assertEqual(img.mode, "RGBA")

        keep_root = self.tmp / "images_keep"
        make_webp(keep_root / "a.webp", "RGBA", (255, 0, 0, 128))
        (keep_root / "a.png").write_bytes(b"old data")

        result = run_cli(
            keep_root,
            "-r",
            "--overwrite",
            "--keep",
            "--workers",
            "1",
            "--progress-interval",
            "0",
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((keep_root / "a.webp").exists())
        self.assertNotEqual((keep_root / "a.png").read_bytes(), b"old data")
        with Image.open(str(keep_root / "a.png")) as img:
            self.assertEqual(img.mode, "RGBA")

    def test_single_file_outdir_produces_stem_output_folder(self):
        source = self.tmp / "photo.webp"
        make_webp(source)

        result = run_cli(
            source, "--outdir", "--workers", "1", "--progress-interval", "0"
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        target = self.tmp / "photo_output" / "photo.png"
        self.assertTrue(target.exists())
        self.assertFalse(source.exists())
        self.assertIn("converted=1", result.stdout)
        self.assertIn("removed_webp=1", result.stdout)

    def test_usage_errors_exit_2_without_report(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        cases = (
            ("outdir", ("--outdir", "-o", str(self.tmp / "out")), "--outdir"),
            ("workers", ("--workers", "-1"), "--workers"),
            ("progress", ("--progress-interval", "-1"), "--progress-interval"),
            ("compress", ("--compress-level", "10"), "--compress-level"),
        )
        for name, flags, expected in cases:
            with self.subTest(case=name):
                report = self.tmp / ("report_%s.json" % name)
                result = run_cli(
                    source, *flags, "--report-json", report
                )

                self.assertEqual(
                    result.returncode, 2, result.stdout + result.stderr
                )
                self.assertIn(expected, result.stderr)
                self.assertFalse(report.exists())
                self.assertTrue(source.exists())

    def test_report_not_written_for_missing_input_help_and_version(self):
        missing_report = self.tmp / "report_missing.json"
        result = run_cli(
            self.tmp / "missing.webp", "--report-json", missing_report
        )

        self.assertEqual(result.returncode, 2)
        self.assertFalse(missing_report.exists())

        help_report = self.tmp / "report_help.json"
        result = run_cli("--help", "--report-json", help_report)

        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout.lower())
        self.assertFalse(help_report.exists())

        version_report = self.tmp / "report_version.json"
        result = run_cli("--version", "--report-json", version_report)

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "webp_to_png_batch.py 2.0.1\n")
        self.assertFalse(version_report.exists())

    def test_cli_cleanup_failure_returns_1_and_report_records_failure(self):
        root = self.tmp / "images"
        source = root / "a.webp"
        make_webp(source)
        report = self.tmp / "cleanup_failure.json"
        failed_cleanup = CleanupResult(
            mode="on-success",
            removed_sources=[],
            removed_empty_dirs=0,
            failed=[CleanupFailure(source, "simulated removal failure")],
        )

        with mock.patch(
            "webp2png.cli.cleanup_originals", return_value=failed_cleanup
        ):
            code, stdout, stderr = self.call_main(
                [
                    root,
                    "--workers",
                    "1",
                    "--report-json",
                    report,
                    "--progress-interval",
                    "0",
                ]
            )

        self.assertEqual(code, 1, stdout + stderr)
        self.assertTrue(source.exists())
        self.assertTrue((root / "a.png").exists())
        self.assertIn(
            "Source cleanup result: removed_webp=0, removed_empty_dirs=0, "
            "failed=1",
            stdout,
        )
        self.assertIn("Failed to remove source file", stderr)
        self.assertIn("simulated removal failure", stderr)
        self.assertTrue(report.exists())
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["cleanup"]["mode"], "on-success")
        self.assertEqual(data["cleanup"]["removed_sources"], [])
        self.assertEqual(data["cleanup"]["removed_empty_dirs"], 0)
        self.assertEqual(
            data["cleanup"]["failed"],
            [{"path": str(source), "error": "simulated removal failure"}],
        )


class ProgressTests(unittest.TestCase):
    def test_format_eta(self):
        self.assertEqual(format_eta(0), "0s")
        self.assertEqual(format_eta(-3), "0s")
        self.assertEqual(format_eta(59), "59s")
        self.assertEqual(format_eta(60), "1m 00s")
        self.assertEqual(format_eta(75), "1m 15s")
        self.assertEqual(format_eta(3600), "1h 00m 00s")
        self.assertEqual(format_eta(3723), "1h 02m 03s")

    def test_progress_text_reports_speed_and_eta(self):
        text = progress_text(done=1, total=2, elapsed=2.0)

        self.assertTrue(text.startswith("["))
        self.assertIn("1/2 50%", text)
        self.assertIn("0.50 f/s", text)
        self.assertIn("ETA 2s", text)

    def test_progress_text_zero_total(self):
        text = progress_text(0, 0, 1.0)

        self.assertIn("0/0 100%", text)
        self.assertIn("0.00 f/s", text)

    def test_reporter_non_tty_never_writes_carriage_returns(self):
        out = io.StringIO()
        err = io.StringIO()
        reporter = ProgressReporter(
            total=2,
            quiet=False,
            interval=0,
            stdout=out,
            stderr=err,
            tty=False,
        )
        reporter.start()
        reporter.status("OK: a -> b.png")
        reporter.fail("FAIL: c (bad)")
        reporter.warning("WARNING: animated")
        reporter.advance()
        reporter.advance()
        reporter.finish()

        self.assertNotIn("\r", out.getvalue())
        self.assertNotIn("\r", err.getvalue())
        self.assertEqual(out.getvalue(), "OK: a -> b.png\n")
        self.assertEqual(
            err.getvalue(), "FAIL: c (bad)\nWARNING: animated\n"
        )

    def test_reporter_quiet_suppresses_progress_and_status(self):
        out = io.StringIO()
        err = io.StringIO()
        reporter = ProgressReporter(
            total=2,
            quiet=True,
            interval=0,
            stdout=out,
            stderr=err,
            tty=True,
        )
        reporter.start()
        reporter.status("OK: a -> b.png")
        reporter.fail("FAIL: c (bad)")
        reporter.warning("WARNING: animated")
        reporter.advance()
        reporter.finish()

        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("OK:", err.getvalue())
        self.assertIn("FAIL: c (bad)", err.getvalue())
        self.assertIn("WARNING: animated", err.getvalue())

    def test_reporter_tty_draws_progress_bar(self):
        out = io.StringIO()
        err = io.StringIO()
        now = [100.0]

        def clock():
            now[0] += 0.5
            return now[0]

        reporter = ProgressReporter(
            total=2,
            quiet=False,
            interval=0,
            stdout=out,
            stderr=err,
            tty=True,
            clock=clock,
        )
        reporter.start()
        reporter.status("SKIP (exists): x.png")
        reporter.advance()
        reporter.advance()
        reporter.finish()

        text = out.getvalue()
        self.assertIn("\r", text)
        self.assertIn("0/2", text)
        self.assertIn("2/2", text)
        self.assertIn("SKIP (exists): x.png\n", text)
        self.assertNotIn("SKIP", err.getvalue())
        self.assertTrue(text.endswith("\n"))


class CleanupHelperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="webp2png_cleanup_test_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), ignore_errors=True)

    @staticmethod
    def _touch(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        return path

    def test_determine_cleanup_mode(self):
        # Arguments: (keep, cleanup_converted, dry_run)
        self.assertEqual(
            determine_cleanup_mode(False, False, False), "on-success"
        )
        self.assertEqual(
            determine_cleanup_mode(False, True, False), "converted-only"
        )
        self.assertEqual(determine_cleanup_mode(True, False, False), "none")
        self.assertEqual(
            determine_cleanup_mode(True, True, False), "none"
        )
        self.assertEqual(determine_cleanup_mode(False, False, True), "none")
        self.assertEqual(determine_cleanup_mode(False, True, True), "none")
        self.assertEqual(determine_cleanup_mode(True, False, True), "none")
        self.assertEqual(determine_cleanup_mode(True, True, True), "none")

    def test_remove_empty_ancestors_deepest_first(self):
        root = self.tmp / "images"
        first = self._touch(root / "a" / "b" / "c.webp")
        second = self._touch(root / "a" / "d.webp")
        first.unlink()
        second.unlink()

        removed = remove_empty_ancestors(root, [first, second])

        self.assertEqual(removed, 2)
        self.assertFalse((root / "a" / "b").exists())
        self.assertFalse((root / "a").exists())
        self.assertTrue(root.is_dir())

    def test_remove_empty_ancestors_keeps_non_empty_parents(self):
        root = self.tmp / "images"
        nested = self._touch(root / "nested" / "a.webp")
        keep = self._touch(root / "nested" / "keep.txt")
        nested.unlink()

        removed = remove_empty_ancestors(root, [nested])

        self.assertEqual(removed, 0)
        self.assertTrue((root / "nested").is_dir())
        self.assertTrue(keep.exists())

    def test_cleanup_skips_on_success_when_there_were_failures(self):
        root = self.tmp / "images"
        source = self._touch(root / "a.webp")

        result = cleanup_originals(
            root, [source], mode="on-success", has_failures=True
        )

        self.assertTrue(source.exists())
        self.assertEqual(result.mode, "on-success")
        self.assertEqual(result.removed_sources, [])
        self.assertEqual(result.removed_empty_dirs, 0)
        self.assertEqual(result.failed, [])

    def test_cleanup_converted_only_removes_with_failures(self):
        root = self.tmp / "images"
        source = self._touch(root / "good.webp")
        remaining = self._touch(root / "keep.webp")

        result = cleanup_originals(
            root, [source], mode="converted-only", has_failures=True
        )

        self.assertFalse(source.exists())
        self.assertTrue(remaining.exists())
        self.assertEqual(result.mode, "converted-only")
        self.assertEqual(result.removed_sources, [source])
        self.assertEqual(result.failed, [])

    def test_cleanup_removes_sources_and_empty_dirs(self):
        root = self.tmp / "images"
        source = self._touch(root / "a" / "b" / "c.webp")
        remaining = self._touch(root / "keep.webp")

        result = cleanup_originals(
            root, [source], mode="on-success", has_failures=False
        )

        self.assertFalse(source.exists())
        self.assertTrue(remaining.exists())
        self.assertEqual(result.removed_sources, [source])
        self.assertEqual(result.removed_empty_dirs, 2)
        self.assertEqual(result.failed, [])
        self.assertTrue(root.is_dir())

    def test_cleanup_none_does_nothing(self):
        root = self.tmp / "images"
        source = self._touch(root / "a.webp")

        result = cleanup_originals(
            root, [source], mode="none", has_failures=False
        )

        self.assertTrue(source.exists())
        self.assertEqual(result.removed_sources, [])
        self.assertEqual(result.removed_empty_dirs, 0)
        self.assertEqual(result.failed, [])

    def test_cleanup_reports_removal_failure(self):
        root = self.tmp / "images"
        source_dir = root / "a.webp"
        source_dir.mkdir(parents=True)

        result = cleanup_originals(
            root, [source_dir], mode="converted-only", has_failures=True
        )

        self.assertTrue(source_dir.is_dir())
        self.assertEqual(result.removed_sources, [])
        self.assertEqual(len(result.failed), 1)
        self.assertEqual(result.failed[0].path, source_dir)
        self.assertTrue(result.failed[0].error)


class ConverterUnitTests(CliTestBase):
    def test_constants(self):
        self.assertEqual(DEFAULT_MAX_WORKERS, 8)
        self.assertEqual(AUTO_PROCESSES_MIN_JOBS, 48)
        self.assertEqual(AUTO_PROCESSES_MIN_SOURCE_BYTES, 15 * 1024 * 1024)
        self.assertEqual(AUTO_SMALL_BATCH_JOBS, 16)
        self.assertEqual(AUTO_SMALL_BATCH_MAX_THREADS, 4)

    def test_choose_executor_thresholds(self):
        self.assertEqual(choose_executor("auto", 0), "threads")
        self.assertEqual(choose_executor("auto", 1), "threads")
        self.assertEqual(choose_executor("auto", 2), "threads")
        self.assertEqual(
            choose_executor("auto", AUTO_PROCESSES_MIN_JOBS - 1), "threads"
        )
        self.assertEqual(
            choose_executor("auto", AUTO_PROCESSES_MIN_JOBS), "processes"
        )
        self.assertEqual(choose_executor("auto", 100), "processes")
        self.assertEqual(
            choose_executor("auto", 2, AUTO_PROCESSES_MIN_SOURCE_BYTES - 1),
            "threads",
        )
        self.assertEqual(
            choose_executor("auto", 2, AUTO_PROCESSES_MIN_SOURCE_BYTES),
            "processes",
        )
        self.assertEqual(
            choose_executor(
                "auto",
                AUTO_PROCESSES_MIN_JOBS - 1,
                AUTO_PROCESSES_MIN_SOURCE_BYTES - 1,
            ),
            "threads",
        )
        self.assertEqual(
            choose_executor(
                "auto",
                AUTO_PROCESSES_MIN_JOBS - 1,
                AUTO_PROCESSES_MIN_SOURCE_BYTES,
            ),
            "processes",
        )
        self.assertEqual(
            choose_executor(
                "threads", 1000, AUTO_PROCESSES_MIN_SOURCE_BYTES * 10
            ),
            "threads",
        )
        self.assertEqual(choose_executor("processes", 1, 0), "processes")
        with self.assertRaises(ValueError):
            choose_executor("bogus", 2)

    def test_resolve_worker_count_default_cap_and_explicit(self):
        with mock.patch("webp2png.converter.os.cpu_count", return_value=32):
            self.assertEqual(resolve_worker_count(0, 1000), 8)
            self.assertEqual(resolve_worker_count(0, 3), 3)
            self.assertEqual(resolve_worker_count(0, 1), 1)
        with mock.patch("webp2png.converter.os.cpu_count", return_value=4):
            self.assertEqual(resolve_worker_count(0, 1000), 4)
        with mock.patch("webp2png.converter.os.cpu_count", return_value=None):
            self.assertEqual(resolve_worker_count(0, 1000), 1)
        self.assertEqual(resolve_worker_count(12, 1000), 12)
        self.assertEqual(resolve_worker_count(12, 5), 5)
        self.assertEqual(resolve_worker_count(1, 1000), 1)
        self.assertEqual(resolve_worker_count(32, 8), 8)

    def test_cap_workers_for_auto_threads(self):
        self.assertEqual(cap_workers_for_auto_threads(8, 2), 4)
        self.assertEqual(cap_workers_for_auto_threads(3, 10), 3)
        self.assertEqual(
            cap_workers_for_auto_threads(8, AUTO_SMALL_BATCH_JOBS - 1), 4
        )
        self.assertEqual(
            cap_workers_for_auto_threads(8, AUTO_SMALL_BATCH_JOBS), 8
        )
        self.assertEqual(cap_workers_for_auto_threads(12, 47), 12)

    def test_sum_source_bytes_ignores_missing_files(self):
        first = self.tmp / "a.webp"
        second = self.tmp / "b.webp"
        missing = self.tmp / "missing.webp"
        first.write_bytes(b"12345")
        second.write_bytes(b"1234567890")

        total = sum_source_bytes(
            source for source in (first, missing, second)
        )

        self.assertEqual(total, 15)


class ExecutionPolicyTests(CliTestBase):
    @staticmethod
    def _make_recording_executors():
        created = []

        class RecordingExecutor:
            kind = "base"

            def __init__(self, max_workers=None):
                created.append((self.kind, max_workers))

            def submit(self, fn, job):
                future = Future()
                try:
                    future.set_result(fn(job))
                except BaseException as exc:
                    future.set_exception(exc)
                return future

            def shutdown(self, wait=True):
                pass

        class FakeThreads(RecordingExecutor):
            kind = "threads"

        class FakeProcesses(RecordingExecutor):
            kind = "processes"

        return created, FakeThreads, FakeProcesses

    def test_auto_small_batch_uses_threads_capped_at_four(self):
        root = self.tmp / "images"
        for index in range(8):
            make_webp(root / ("f%d.webp" % index))
        created, fake_threads, fake_processes = self._make_recording_executors()

        with mock.patch(
            "webp2png.converter.os.cpu_count", return_value=32
        ), mock.patch(
            "webp2png.cli.ThreadPoolExecutor", fake_threads
        ), mock.patch(
            "webp2png.cli.ProcessPoolExecutor", fake_processes
        ):
            code, stdout, stderr = self.call_main(
                [root, "-r", "--progress-interval", "0"]
            )

        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(created, [("threads", 4)])
        self.assertIn("converted=8", stdout)

    def test_auto_processes_for_48_jobs(self):
        root = self.tmp / "many"
        for index in range(AUTO_PROCESSES_MIN_JOBS):
            make_webp(root / ("f%02d.webp" % index))
        created, fake_threads, fake_processes = self._make_recording_executors()

        with mock.patch(
            "webp2png.converter.os.cpu_count", return_value=32
        ), mock.patch(
            "webp2png.cli.ThreadPoolExecutor", fake_threads
        ), mock.patch(
            "webp2png.cli.ProcessPoolExecutor", fake_processes
        ):
            code, stdout, stderr = self.call_main(
                [root, "-r", "-q", "--progress-interval", "0"]
            )

        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(created, [("processes", 8)])
        self.assertIn("converted=48", stdout)

    def test_explicit_threads_ignores_auto_small_batch_cap(self):
        root = self.tmp / "images_explicit"
        for index in range(8):
            make_webp(root / ("f%d.webp" % index))
        created, fake_threads, fake_processes = self._make_recording_executors()

        with mock.patch(
            "webp2png.converter.os.cpu_count", return_value=32
        ), mock.patch(
            "webp2png.cli.ThreadPoolExecutor", fake_threads
        ), mock.patch(
            "webp2png.cli.ProcessPoolExecutor", fake_processes
        ):
            code, stdout, stderr = self.call_main(
                [
                    root,
                    "-r",
                    "--executor",
                    "threads",
                    "--progress-interval",
                    "0",
                ]
            )

        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(created, [("threads", 8)])
        self.assertIn("converted=8", stdout)

    def test_auto_runs_inline_when_single_worker(self):
        root = self.tmp / "images_inline"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")
        created, fake_threads, fake_processes = self._make_recording_executors()

        with mock.patch(
            "webp2png.cli.ThreadPoolExecutor", fake_threads
        ), mock.patch(
            "webp2png.cli.ProcessPoolExecutor", fake_processes
        ):
            code, stdout, stderr = self.call_main(
                [root, "-r", "--workers", "1", "--progress-interval", "0"]
            )

        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(created, [])
        self.assertIn("converted=2", stdout)


if __name__ == "__main__":
    unittest.main()
