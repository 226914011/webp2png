import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "webp_to_png_batch.py"


def make_webp(path, mode="RGB", color=(10, 20, 30)):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(mode, (8, 8), color)
    img.save(str(path), format="WEBP", lossless=True)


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


class ConverterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="webp2png_test_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), ignore_errors=True)

    def test_in_place_conversion_preserves_mode_and_cleans_up(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp", "RGB", (10, 20, 30))
        make_webp(root / "sub" / "b.webp", "RGBA", (10, 20, 30, 128))

        result = run_cli(root, "-r", "--workers", "2", "--progress-interval", "0")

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

    def test_skipped_source_is_not_removed(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")
        make_webp(root / "b.webp")
        (root / "a.png").write_bytes(b"existing")

        result = run_cli(root, "-r", "--workers", "1", "--progress-interval", "0")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertEqual((root / "a.png").read_bytes(), b"existing")
        self.assertFalse((root / "b.webp").exists())
        self.assertTrue((root / "b.png").exists())
        self.assertIn("skipped=1", result.stdout)

    def test_keep_preserves_originals(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(root, "-r", "--workers", "1", "--keep")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertTrue((root / "a.png").exists())

    def test_outdir_mode(self):
        root = self.tmp / "images"
        make_webp(root / "nested" / "a.webp")

        result = run_cli(root, "-r", "--outdir", "--workers", "1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        output = self.tmp / "images_output" / "nested" / "a.png"
        self.assertTrue(output.exists())
        self.assertFalse((root / "nested" / "a.webp").exists())
        self.assertFalse((root / "nested").exists())
        self.assertTrue(root.is_dir())

    def test_dry_run_makes_no_changes(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp")

        result = run_cli(root, "-r", "--dry-run", "--workers", "1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((root / "a.webp").exists())
        self.assertFalse((root / "a.png").exists())
        self.assertIn("Dry run", result.stdout)

    def test_failure_keeps_all_sources(self):
        root = self.tmp / "images"
        make_webp(root / "good.webp")
        (root / "bad.webp").write_bytes(b"not a webp file")

        result = run_cli(root, "-r", "--workers", "1")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue((root / "good.png").exists())
        self.assertFalse((root / "bad.png").exists())
        self.assertTrue((root / "good.webp").exists())
        self.assertTrue((root / "bad.webp").exists())
        self.assertIn("failed=1", result.stdout)

    def test_overwrite_replaces_existing_png(self):
        root = self.tmp / "images"
        make_webp(root / "a.webp", "RGBA", (255, 0, 0, 128))
        (root / "a.png").write_bytes(b"old data")

        result = run_cli(root, "-r", "--overwrite", "--workers", "1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "a.webp").exists())
        with Image.open(str(root / "a.png")) as img:
            self.assertEqual(img.mode, "RGBA")

    def test_single_file_with_custom_output(self):
        source = self.tmp / "one.webp"
        make_webp(source)
        target = self.tmp / "out" / "result.png"

        result = run_cli(source, "-o", target, "--workers", "1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(target.exists())
        self.assertFalse(source.exists())

    def test_negative_workers_is_rejected(self):
        source = self.tmp / "one.webp"
        make_webp(source)

        result = run_cli(source, "--workers", "-1")

        self.assertEqual(result.returncode, 2)
        self.assertIn("--workers must be 0 or greater", result.stderr)


if __name__ == "__main__":
    unittest.main()
