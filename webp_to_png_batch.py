#!/usr/bin/env python3
"""
Batch WebP to PNG converter.

Examples:
    python webp_to_png_batch.py "C:/images" -o "C:/converted" -r
    python webp_to_png_batch.py "C:/images/photo.webp" --overwrite
"""

from __future__ import annotations

import os
import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Iterable, List, Optional, Tuple


WEBP_SUFFIX = ".webp"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert one or many .webp files to .png"
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Input .webp file or folder containing .webp files",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=(
            "Output file/folder. For single-file input, can be a target file or folder. "
            "For directory input, should be a folder."
        ),
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Search subfolders when input is a directory",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing .png files",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be converted without writing files",
    )
    parser.add_argument(
        "--optimize",
        action="store_true",
        help="Enable PNG optimization",
    )
    parser.add_argument(
        "--compress-level",
        type=int,
        default=6,
        choices=range(0, 10),
        metavar="0-9",
        help="PNG compression level (0 fast, 9 smallest). Default: 6",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help=(
            "Number of files to convert at the same time. 0 uses the CPU count "
            "(recommended for large batches)."
        ),
    )
    parser.add_argument(
        "--outdir",
        action="store_true",
        help=(
            "Write converted PNG files to a sibling folder named "
            "<master_folder>_output."
        ),
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help=(
            "Keep original source file/folder after conversion. "
            "By default, originals are removed only when conversion has zero failures."
        ),
    )
    parser.add_argument(
        "--progress-interval",
        type=float,
        default=0.1,
        help=(
            "Minimum time in seconds between progress bar redraws. "
            "Higher values reduce terminal flicker. Default: 0.1"
        ),
    )
    args = parser.parse_args()
    if args.outdir and args.output is not None:
        parser.error("Cannot use --outdir together with -o/--output.")
    return args


def derive_outdir(input_path: Path) -> Path:
    if input_path.is_dir():
        return input_path.parent / (input_path.name + "_output")
    return input_path.parent / (input_path.stem + "_output")


def cleanup_input_dir_sources(input_path: Path) -> Tuple[int, int, int]:
    removed_webp = 0
    failed_webp = 0
    removed_empty_dirs = 0

    for src in input_path.rglob("*"):
        if not src.is_file() or src.suffix.lower() != WEBP_SUFFIX:
            continue
        try:
            src.unlink()
            removed_webp += 1
        except Exception:
            failed_webp += 1

    # Remove empty child directories, but never remove the input root folder itself.
    dirs = [p for p in input_path.rglob("*") if p.is_dir()]
    dirs.sort(key=lambda p: len(p.parts), reverse=True)
    for folder in dirs:
        try:
            next(folder.iterdir())
        except StopIteration:
            try:
                folder.rmdir()
                removed_empty_dirs += 1
            except Exception:
                pass
        except Exception:
            pass

    return removed_webp, failed_webp, removed_empty_dirs


def remove_originals_after_success(
    input_path: Path,
    keep: bool,
    dry_run: bool,
    exit_code: int,
) -> int:
    if keep:
        print("Keeping original source because --keep was provided.")
        return exit_code

    if dry_run:
        print("DRY-RUN: original source removal skipped.")
        return exit_code

    if exit_code != 0:
        print("Original source not removed because conversion had failures.")
        return exit_code

    if input_path.is_file():
        try:
            input_path.unlink()
            print("Removed original source file: {0}".format(input_path))
        except Exception as exc:  # pragma: no cover - filesystem permission errors
            print("Failed to remove source file: {0}".format(exc))
            return 1
        return exit_code

    if input_path.is_dir():
        removed_count, failed_count, removed_empty_dirs = cleanup_input_dir_sources(
            input_path
        )
        print(
            "Source cleanup result: removed_webp={0}, removed_empty_dirs={1}, failed={2}".format(
                removed_count,
                removed_empty_dirs,
                failed_count,
            )
        )
        print("Kept input root folder: {0}".format(input_path))
        return 1 if failed_count else exit_code

    print("Original source path no longer exists; nothing to remove.")
    return exit_code


def find_webp_files(input_path: Path, recursive: bool) -> List[Path]:
    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() == WEBP_SUFFIX else []

    if not input_path.is_dir():
        return []

    globber = input_path.rglob if recursive else input_path.glob
    return [p for p in globber("*") if p.is_file() and p.suffix.lower() == WEBP_SUFFIX]


def destination_for(
    source_file: Path,
    input_root: Path,
    output: Optional[Path],
    input_is_file: bool,
) -> Path:
    if output is None:
        return source_file.with_suffix(".png")

    if input_is_file:
        if output.suffix.lower() == ".png":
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


def convert_file(source: Path, target: Path, optimize: bool, compress_level: int) -> None:
    from PIL import Image

    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as img:
        # Convert to RGBA to preserve alpha when present.
        converted = img.convert("RGBA")
        converted.save(
            target,
            format="PNG",
            optimize=optimize,
            compress_level=compress_level,
        )


def convert_job(job: Tuple[Path, Path, bool, int]) -> Tuple[Path, Path, Optional[str]]:
    source, target, optimize, compress_level = job
    try:
        convert_file(source, target, optimize=optimize, compress_level=compress_level)
        return source, target, None
    except Exception as exc:  # pragma: no cover - runtime IO/image errors
        return source, target, str(exc)


def format_eta(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours > 0:
        return "{0}h {1:02d}m {2:02d}s".format(hours, minutes, secs)
    if minutes > 0:
        return "{0}m {1:02d}s".format(minutes, secs)
    return "{0}s".format(secs)


def progress_text(done: int, total: int, elapsed: float, width: int = 28) -> str:
    if total <= 0:
        return "[----------------------------] 0/0 100% | 0.00 f/s | ETA 0s"

    ratio = done / float(total)
    filled = int(width * ratio)
    if filled > width:
        filled = width
    if filled < 0:
        filled = 0
    bar = "#" * filled + "-" * (width - filled)
    percent = int(ratio * 100)
    if percent > 100:
        percent = 100
    if percent < 0:
        percent = 0

    speed = 0.0
    if elapsed > 0:
        speed = done / elapsed

    remaining = total - done
    if speed > 0 and remaining > 0:
        eta = format_eta(remaining / speed)
    else:
        eta = "0s" if remaining <= 0 else "--"

    return "[{0}] {1}/{2} {3}% | {4:.2f} f/s | ETA {5}".format(
        bar,
        done,
        total,
        percent,
        speed,
        eta,
    )


def write_progress(done: int, total: int, elapsed: float, last_length: int) -> int:
    text = progress_text(done, total, elapsed)
    padded = text.ljust(last_length)
    sys.stdout.write("\r" + padded)
    sys.stdout.flush()
    return len(text)


def maybe_write_progress(
    done: int,
    total: int,
    elapsed: float,
    last_length: int,
    last_draw_at: float,
    min_interval: float,
    force: bool = False,
) -> Tuple[int, float]:
    now = time.time()
    if force or (now - last_draw_at) >= min_interval:
        new_length = write_progress(done, total, elapsed, last_length)
        return new_length, now
    return last_length, last_draw_at


def log_status(
    message: str,
    done: int,
    total: int,
    elapsed: float,
    last_length: int,
    last_draw_at: float,
    min_interval: float,
) -> Tuple[int, float]:
    # Move off the progress line, print status, then redraw progress at the bottom.
    sys.stdout.write("\r")
    sys.stdout.flush()
    sys.stdout.write(message + "\n")
    sys.stdout.flush()
    return maybe_write_progress(
        done,
        total,
        elapsed,
        last_length,
        last_draw_at,
        min_interval,
        force=False,
    )


def run_conversion(
    files: Iterable[Path],
    input_path: Path,
    output: Optional[Path],
    overwrite: bool,
    dry_run: bool,
    optimize: bool,
    compress_level: int,
    workers: int,
    progress_interval: float,
) -> int:
    converted_count = 0
    skipped_count = 0
    failed_count = 0
    pending_jobs: List[Tuple[Path, Path, bool, int]] = []
    completed_count = 0
    files_list = list(files)
    total_files = len(files_list)
    last_progress_length = 0
    started_at = time.time()
    last_draw_at = 0.0

    if progress_interval < 0:
        progress_interval = 0.0

    last_progress_length, last_draw_at = maybe_write_progress(
        0,
        total_files,
        0.0,
        last_progress_length,
        last_draw_at,
        progress_interval,
        force=True,
    )

    input_is_file = input_path.is_file()
    input_root = input_path.parent if input_is_file else input_path

    for src in files_list:
        dst = destination_for(src, input_root, output, input_is_file)

        if dst.exists() and not overwrite:
            last_progress_length, last_draw_at = log_status(
                f"SKIP (exists): {dst}",
                completed_count + 1,
                total_files,
                time.time() - started_at,
                last_progress_length,
                last_draw_at,
                progress_interval,
            )
            skipped_count += 1
            completed_count += 1
            continue

        if dry_run:
            last_progress_length, last_draw_at = log_status(
                f"DRY-RUN: {src} -> {dst}",
                completed_count + 1,
                total_files,
                time.time() - started_at,
                last_progress_length,
                last_draw_at,
                progress_interval,
            )
            converted_count += 1
            completed_count += 1
            continue

        pending_jobs.append((src, dst, optimize, compress_level))

    if pending_jobs:
        if workers <= 0:
            workers = os.cpu_count() or 1
        workers = max(1, min(workers, len(pending_jobs)))

        if workers == 1:
            for job in pending_jobs:
                source, target, error = convert_job(job)
                if error is None:
                    message = f"OK: {source} -> {target}"
                    converted_count += 1
                else:
                    message = f"FAIL: {source} ({error})"
                    failed_count += 1
                completed_count += 1
                last_progress_length, last_draw_at = log_status(
                    message,
                    completed_count,
                    total_files,
                    time.time() - started_at,
                    last_progress_length,
                    last_draw_at,
                    progress_interval,
                )
        else:
            with ProcessPoolExecutor(max_workers=workers) as executor:
                future_map = {executor.submit(convert_job, job): job for job in pending_jobs}
                for future in as_completed(future_map):
                    source, target, error = future.result()
                    if error is None:
                        message = f"OK: {source} -> {target}"
                        converted_count += 1
                    else:
                        message = f"FAIL: {source} ({error})"
                        failed_count += 1
                    completed_count += 1
                    last_progress_length, last_draw_at = log_status(
                        message,
                        completed_count,
                        total_files,
                        time.time() - started_at,
                        last_progress_length,
                        last_draw_at,
                        progress_interval,
                    )

    last_progress_length, last_draw_at = maybe_write_progress(
        completed_count,
        total_files,
        time.time() - started_at,
        last_progress_length,
        last_draw_at,
        progress_interval,
        force=True,
    )
    sys.stdout.write("\n")
    sys.stdout.flush()
    print(
        f"\nDone. converted={converted_count}, skipped={skipped_count}, failed={failed_count}"
    )

    return 1 if failed_count else 0


def main() -> int:
    args = parse_args()
    input_path = args.input

    if not input_path.exists():
        print(f"Input not found: {input_path}")
        return 2

    files = find_webp_files(input_path, recursive=args.recursive)
    if not files:
        print("No .webp files found.")
        return 0

    ensure_pillow_imported()

    effective_output = args.output
    if args.outdir:
        effective_output = derive_outdir(input_path)

    exit_code = run_conversion(
        files=files,
        input_path=input_path,
        output=effective_output,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
        optimize=args.optimize,
        compress_level=args.compress_level,
        workers=args.workers,
        progress_interval=args.progress_interval,
    )

    return remove_originals_after_success(
        input_path=input_path,
        keep=args.keep,
        dry_run=args.dry_run,
        exit_code=exit_code,
    )



if __name__ == "__main__":
    raise SystemExit(main())
