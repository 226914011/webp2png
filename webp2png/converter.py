"""Core conversion primitives for the WebP to PNG converter."""

import os
import tempfile
from pathlib import Path
from typing import Iterable, List, NamedTuple, Optional, Tuple

WEBP_SUFFIX = ".webp"
PNG_SUFFIX = ".png"

DEFAULT_MAX_WORKERS = 8
AUTO_PROCESSES_MIN_JOBS = 48
AUTO_PROCESSES_MIN_SOURCE_BYTES = 15 * 1024 * 1024
AUTO_SMALL_BATCH_JOBS = 16
AUTO_SMALL_BATCH_MAX_THREADS = 4


class JobResult(NamedTuple):
    source: Path
    target: Path
    error: Optional[str]
    warning: Optional[str]


class ConversionEntry(NamedTuple):
    source: Path
    target: Path


class FailureEntry(NamedTuple):
    source: Path
    target: Path
    error: str


class ConversionSummary(NamedTuple):
    exit_code: int
    total: int
    converted: int
    skipped: int
    failed: int
    dry_run: int
    converted_sources: List[Path]
    converted_items: List[ConversionEntry]
    skipped_items: List[ConversionEntry]
    dry_run_items: List[ConversionEntry]
    failed_items: List[FailureEntry]


def derive_outdir(input_path: Path) -> Path:
    if input_path.is_dir():
        return input_path.parent / (input_path.name + "_output")
    return input_path.parent / (input_path.stem + "_output")


def find_webp_files(input_path: Path, recursive: bool) -> List[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() == WEBP_SUFFIX:
            return [input_path]
        return []

    if not input_path.is_dir():
        return []

    globber = input_path.rglob if recursive else input_path.glob
    # Sorting keeps progress output deterministic across runs and platforms.
    return sorted(
        p for p in globber("*") if p.is_file() and p.suffix.lower() == WEBP_SUFFIX
    )


def destination_for(
    source_file: Path,
    input_root: Path,
    output: Optional[Path],
    input_is_file: bool,
) -> Path:
    if output is None:
        return source_file.with_suffix(".png")

    if input_is_file:
        if output.suffix.lower() == PNG_SUFFIX:
            return output
        return output / source_file.with_suffix(".png").name

    # Directory mode: preserve source folder structure under output root.
    relative = source_file.relative_to(input_root)
    return output / relative.with_suffix(".png")


def ensure_pillow_imported() -> None:
    try:
        import PIL  # noqa: F401
    except ImportError as exc:
        raise SystemExit(
            "Pillow is required. Install it with: pip install pillow"
        ) from exc


def image_has_alpha(img: "Image.Image") -> bool:
    """Return True when the image carries transparency information."""
    if img.mode in ("RGBA", "LA", "PA"):
        return True
    return "transparency" in img.info


def convert_file(
    source: Path,
    target: Path,
    optimize: bool = False,
    compress_level: int = 6,
) -> Optional[str]:
    """Convert one image to PNG.

    Returns a warning message when the source is an animated WebP, otherwise
    None. Animated files are reduced to their first frame.
    """
    # Imported lazily so only workers that actually convert images load Pillow.
    from PIL import Image, ImageOps

    source = Path(source)
    target = Path(target)
    if target.is_dir():
        raise ValueError("destination is a directory: {0}".format(target))
    target.parent.mkdir(parents=True, exist_ok=True)

    warning = None
    with Image.open(source) as img:
        n_frames = getattr(img, "n_frames", 1)
        if n_frames > 1:
            warning = (
                "WARNING: {0} is an animated WebP ({1} frames); "
                "only the first frame was converted."
            ).format(source, n_frames)

        # Honour EXIF orientation before saving a format without EXIF.
        img = ImageOps.exif_transpose(img)
        if image_has_alpha(img):
            converted = img.convert("RGBA")
        else:
            # Opaque images stay RGB: smaller PNGs than forced RGBA.
            converted = img.convert("RGB")

        try:
            # Write to a temporary file first so a failed save never leaves a
            # truncated or half-written PNG at the destination path.
            fd, temp_name = tempfile.mkstemp(
                prefix=target.name + ".",
                suffix=".tmp",
                dir=str(target.parent),
            )
            os.close(fd)
            try:
                converted.save(
                    temp_name,
                    format="PNG",
                    optimize=optimize,
                    compress_level=compress_level,
                )
                os.replace(temp_name, str(target))
            except Exception:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
                raise
        finally:
            converted.close()
    return warning


def convert_job(job: Tuple[Path, Path, bool, int]) -> JobResult:
    source, target, optimize, compress_level = job
    source = Path(source)
    target = Path(target)
    try:
        warning = convert_file(
            source,
            target,
            optimize=optimize,
            compress_level=compress_level,
        )
        return JobResult(source, target, None, warning)
    except Exception as exc:
        error = str(exc) or exc.__class__.__name__
        return JobResult(source, target, error, None)


def choose_executor(
    mode: str,
    job_count: int,
    total_source_bytes: int = 0,
) -> str:
    """Resolve the requested executor mode to 'threads' or 'processes'."""
    if mode == "threads":
        return "threads"
    if mode == "processes":
        return "processes"
    if mode != "auto":
        raise ValueError("unknown executor mode: {0}".format(mode))
    # Benchmarks: threads win for small batches, while process pools pay off
    # once there are many files or a sizeable amount of source data.
    if (
        job_count >= AUTO_PROCESSES_MIN_JOBS
        or total_source_bytes >= AUTO_PROCESSES_MIN_SOURCE_BYTES
    ):
        return "processes"
    return "threads"


def cap_workers_for_auto_threads(workers: int, job_count: int) -> int:
    """Apply the small-batch worker cap used by auto mode with threads."""
    if job_count < AUTO_SMALL_BATCH_JOBS:
        return min(workers, AUTO_SMALL_BATCH_MAX_THREADS)
    return workers


def sum_source_bytes(sources: Iterable[Path]) -> int:
    """Sum source file sizes, ignoring files whose size cannot be read."""
    total = 0
    for source in sources:
        try:
            total += os.path.getsize(str(source))
        except OSError:
            continue
    return total


def resolve_worker_count(workers: int, job_count: int) -> int:
    if workers <= 0:
        workers = min(DEFAULT_MAX_WORKERS, os.cpu_count() or 1)
    return max(1, min(workers, max(1, job_count)))
