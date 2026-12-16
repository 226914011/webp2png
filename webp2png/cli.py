"""Command line interface and run orchestration."""

import argparse
import sys
from concurrent.futures import (
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    as_completed,
)
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from . import __version__
from .cleanup import CleanupResult, cleanup_originals, determine_cleanup_mode
from .converter import (
    PNG_SUFFIX,
    ConversionEntry,
    ConversionSummary,
    FailureEntry,
    JobResult,
    cap_workers_for_auto_threads,
    choose_executor,
    convert_job,
    derive_outdir,
    destination_for,
    ensure_pillow_imported,
    find_webp_files,
    resolve_worker_count,
    sum_source_bytes,
)
from .progress import ProgressReporter
from .report import build_report, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert one or many .webp files to .png",
        epilog=(
            "Originals are kept by default. Pass --delete-originals to remove\n"
            "successfully converted sources after a fully successful run.\n"
            "--keep is deprecated and only kept for backward compatibility.\n"
            "\n"
            "Exit codes: 0 success; 1 conversion, cleanup, or report failure;\n"
            "2 invalid input, usage, or output path; 130 interrupted by user."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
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
            "Output file/folder. For single-file input, can be a target .png file "
            "or a folder. For directory input, must be a folder."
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
        help=(
            "Show what would be converted without writing PNGs or deleting "
            "originals"
        ),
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
            "Number of files to convert at the same time. 0 (default) uses up "
            "to 8 workers, never more than the CPU count."
        ),
    )
    parser.add_argument(
        "--outdir",
        action="store_true",
        help=(
            "Write converted PNG files to a sibling folder named "
            "<input folder>_output (or <stem>_output for a single file)."
        ),
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help=(
            "(deprecated) Originals are kept by default. Kept for backward "
            "compatibility; cannot be combined with --delete-originals or "
            "--cleanup-converted."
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
    parser.add_argument(
        "--delete-originals",
        action="store_true",
        help=(
            "Remove original .webp sources after conversion. Cleanup only runs "
            "when the whole run has zero failures. Originals are kept by default."
        ),
    )
    parser.add_argument(
        "--cleanup-converted",
        action="store_true",
        help=(
            "With --delete-originals, remove every successfully converted source "
            "even if other files failed. Requires --delete-originals."
        ),
    )
    parser.add_argument(
        "--executor",
        choices=("auto", "threads", "processes"),
        default="auto",
        help=(
            "Conversion executor: 'threads' uses threads, 'processes' uses "
            "processes, and 'auto' picks threads for small batches and processes "
            "for large batches (48 or more pending jobs or at least 15 MiB of "
            "source images). "
            "Default: auto"
        ),
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help=(
            "Suppress the live progress bar and per-file OK/SKIP/DRY-RUN lines. "
            "The final summary, failure summary, warnings, and cleanup result "
            "are still printed."
        ),
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        metavar="PATH",
        help="Write a JSON report of the run to PATH (parent folders are created).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="webp_to_png_batch.py {0}".format(__version__),
        help="Show version and exit.",
    )
    return parser


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.outdir and args.output is not None:
        parser.error("Cannot use --outdir together with -o/--output.")
    if args.workers < 0:
        parser.error("--workers must be 0 or greater.")
    if args.progress_interval < 0:
        parser.error("--progress-interval must be 0 or greater.")
    if args.keep and (args.delete_originals or args.cleanup_converted):
        parser.error(
            "--keep cannot be combined with --delete-originals or "
            "--cleanup-converted."
        )
    if args.cleanup_converted and not args.delete_originals:
        parser.error("--cleanup-converted requires --delete-originals.")
    return args


def configure_output_streams() -> None:
    """Make stdout/stderr tolerate unencodable characters on legacy code pages.

    Non-TTY streams also get LF-only newlines so redirected output never
    contains carriage returns.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            non_tty = not stream.isatty()
        except Exception:
            non_tty = False
        try:
            if non_tty:
                reconfigure(errors="replace", newline="\n")
            else:
                reconfigure(errors="replace")
        except Exception:
            try:
                reconfigure(errors="replace")
            except Exception:
                pass


def validate_output_path(
    input_path: Path,
    effective_output: Optional[Path],
    outdir: bool,
    explicit_output: Optional[Path],
) -> Optional[str]:
    if effective_output is not None and (input_path.is_dir() or outdir):
        if effective_output.exists() and not effective_output.is_dir():
            return "Output path exists and is not a directory: {0}".format(
                effective_output
            )
    if input_path.is_file() and explicit_output is not None:
        if (
            explicit_output.suffix.lower() == PNG_SUFFIX
            and explicit_output.is_dir()
        ):
            return "Output path is a directory: {0}".format(explicit_output)
    return None


def run_conversion(
    files: Iterable[Path],
    input_path: Path,
    output: Optional[Path],
    overwrite: bool,
    dry_run: bool,
    optimize: bool,
    compress_level: int,
    workers: int,
    progress_interval: float = 0.1,
    executor: str = "auto",
    quiet: bool = False,
) -> ConversionSummary:
    files_list = list(files)
    converted_items: List[ConversionEntry] = []
    skipped_items: List[ConversionEntry] = []
    dry_run_items: List[ConversionEntry] = []
    failed_items: List[FailureEntry] = []
    pending_jobs: List[Tuple[Path, Path, bool, int]] = []

    reporter = ProgressReporter(total=0, quiet=quiet, interval=progress_interval)
    input_is_file = input_path.is_file()
    input_root = input_path.parent if input_is_file else input_path

    for src in files_list:
        dst = destination_for(src, input_root, output, input_is_file)

        if dst.is_dir():
            error = "destination is a directory: {0}".format(dst)
            failed_items.append(FailureEntry(src, dst, error))
            reporter.fail("FAIL: {0} ({1})".format(src, error))
            continue

        if dst.exists() and not overwrite:
            skipped_items.append(ConversionEntry(src, dst))
            reporter.status("SKIP (exists): {0}".format(dst))
            continue

        if dry_run:
            dry_run_items.append(ConversionEntry(src, dst))
            reporter.status("DRY-RUN: {0} -> {1}".format(src, dst))
            continue

        pending_jobs.append((src, dst, optimize, compress_level))

    reporter.set_total(len(pending_jobs))
    reporter.start()
    warned_sources = set()

    def record(result: JobResult) -> None:
        if result.error is None:
            converted_items.append(ConversionEntry(result.source, result.target))
            reporter.status(
                "OK: {0} -> {1}".format(result.source, result.target)
            )
        else:
            failed_items.append(
                FailureEntry(result.source, result.target, result.error)
            )
            reporter.fail(
                "FAIL: {0} ({1})".format(result.source, result.error)
            )
        if result.warning and result.source not in warned_sources:
            warned_sources.add(result.source)
            reporter.warning(result.warning)
        reporter.advance()

    if pending_jobs:
        job_count = len(pending_jobs)
        resolved_workers = resolve_worker_count(workers, job_count)
        effective_workers = resolved_workers
        run_inline = False
        if executor == "auto" and (resolved_workers <= 1 or job_count <= 1):
            # With a single effective worker (or job), auto mode runs inline.
            run_inline = True
        else:
            total_source_bytes = sum_source_bytes(
                job[0] for job in pending_jobs
            )
            executor_mode = choose_executor(
                executor,
                job_count,
                total_source_bytes,
            )
            if executor == "auto" and executor_mode == "threads":
                effective_workers = cap_workers_for_auto_threads(
                    resolved_workers,
                    job_count,
                )

        if run_inline:
            for job in pending_jobs:
                record(convert_job(job))
        else:
            executor_cls = (
                ThreadPoolExecutor
                if executor_mode == "threads"
                else ProcessPoolExecutor
            )
            pool = executor_cls(max_workers=effective_workers)
            future_map: Dict[Future, Tuple[Path, Path, bool, int]] = {}
            try:
                future_map = {
                    pool.submit(convert_job, job): job for job in pending_jobs
                }
                for future in as_completed(future_map):
                    job = future_map[future]
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = JobResult(
                            job[0],
                            job[1],
                            str(exc) or exc.__class__.__name__,
                            None,
                        )
                    record(result)
            except KeyboardInterrupt:
                for future in future_map:
                    future.cancel()
                pool.shutdown(wait=False)
                raise
            except BaseException:
                pool.shutdown(wait=True)
                raise
            else:
                pool.shutdown(wait=True)

    reporter.finish()

    converted_count = len(converted_items)
    skipped_count = len(skipped_items)
    failed_count = len(failed_items)
    dry_run_count = len(dry_run_items)
    summary = ConversionSummary(
        exit_code=1 if failed_count else 0,
        total=len(files_list),
        converted=converted_count,
        skipped=skipped_count,
        failed=failed_count,
        dry_run=dry_run_count,
        converted_sources=[entry.source for entry in converted_items],
        converted_items=converted_items,
        skipped_items=skipped_items,
        dry_run_items=dry_run_items,
        failed_items=failed_items,
    )

    print(
        "Done. converted={0}, skipped={1}, failed={2}".format(
            converted_count,
            skipped_count,
            failed_count,
        )
    )
    if dry_run:
        print(
            "Dry run: {0} file(s) would be converted.".format(dry_run_count)
        )
    if failed_items:
        print("Failed conversions ({0}):".format(len(failed_items)), file=sys.stderr)
        for failure in failed_items:
            print(
                "  {0}: {1}".format(failure.source, failure.error),
                file=sys.stderr,
            )
    return summary


def print_cleanup_result(
    input_path: Path,
    summary: ConversionSummary,
    cleanup_result: CleanupResult,
    dry_run: bool,
    delete_originals: bool,
    keep: bool,
) -> None:
    mode = cleanup_result.mode
    if mode == "none":
        if dry_run and delete_originals:
            print("Dry run: original source removal skipped.")
        elif keep:
            print(
                "Originals kept (--keep is deprecated; originals are kept by default)."
            )
        else:
            print(
                "Originals kept by default (pass --delete-originals to remove "
                "converted sources)."
            )
        return
    if mode == "on-success" and summary.failed > 0:
        print("Original sources not removed because conversion had failures.")
        return
    if not summary.converted_sources:
        print("No converted source files to remove.")
        return
    for failure in cleanup_result.failed:
        print(
            "ERROR: Failed to remove source file: {0} ({1})".format(
                failure.path, failure.error
            ),
            file=sys.stderr,
        )
    print(
        "Source cleanup result: removed_webp={0}, removed_empty_dirs={1}, "
        "failed={2}".format(
            len(cleanup_result.removed_sources),
            cleanup_result.removed_empty_dirs,
            len(cleanup_result.failed),
        )
    )
    if input_path.is_dir():
        print("Kept input root folder: {0}".format(input_path))


def _system_exit_code(exc: SystemExit) -> int:
    code = exc.code
    if code is None:
        return 0
    if isinstance(code, int):
        return code
    print(code, file=sys.stderr)
    return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_output_streams()
    try:
        args = parse_args(argv)
    except SystemExit as exc:
        return _system_exit_code(exc)

    if args.keep:
        print(
            "WARNING: --keep is deprecated; originals are kept by default.",
            file=sys.stderr,
        )

    started_at = datetime.now().astimezone()
    input_path = args.input
    if not input_path.exists():
        # Kept on stdout for backward compatibility.
        print("Input not found: {0}".format(input_path))
        return 2

    effective_output = args.output
    if args.outdir:
        effective_output = derive_outdir(input_path)

    validation_error = validate_output_path(
        input_path,
        effective_output,
        args.outdir,
        args.output,
    )
    if validation_error is not None:
        print("ERROR: {0}".format(validation_error), file=sys.stderr)
        return 2

    files = find_webp_files(input_path, recursive=args.recursive)
    if not files:
        print("No .webp files found.")
        return 0

    try:
        ensure_pillow_imported()
    except SystemExit as exc:
        message = str(exc)
        if message:
            print(message, file=sys.stderr)
        return 1

    try:
        summary = run_conversion(
            files=files,
            input_path=input_path,
            output=effective_output,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
            optimize=args.optimize,
            compress_level=args.compress_level,
            workers=args.workers,
            progress_interval=args.progress_interval,
            executor=args.executor,
            quiet=args.quiet,
        )
    except KeyboardInterrupt:
        sys.stdout.write("\n")
        sys.stdout.flush()
        print("Interrupted. No original source files were removed.")
        return 130

    try:
        cleanup_mode = determine_cleanup_mode(
            args.delete_originals,
            args.cleanup_converted,
            args.dry_run,
        )
        cleanup_result = cleanup_originals(
            input_path=input_path,
            converted_sources=summary.converted_sources,
            mode=cleanup_mode,
            has_failures=summary.failed > 0,
        )

        exit_code = 1 if summary.failed else 0
        if cleanup_result.failed:
            exit_code = 1

        print_cleanup_result(
            input_path=input_path,
            summary=summary,
            cleanup_result=cleanup_result,
            dry_run=args.dry_run,
            delete_originals=args.delete_originals,
            keep=args.keep,
        )

        if args.report_json is not None:
            finished_at = datetime.now().astimezone()
            options = {
                "recursive": bool(args.recursive),
                "overwrite": bool(args.overwrite),
                "dry_run": bool(args.dry_run),
                "optimize": bool(args.optimize),
                "compress_level": int(args.compress_level),
                "workers": int(args.workers),
                "executor": args.executor,
            }
            report = build_report(
                started_at=started_at,
                finished_at=finished_at,
                input_path=input_path,
                output_path=effective_output,
                options=options,
                summary=summary,
                cleanup=cleanup_result,
            )
            try:
                write_report(args.report_json, report)
            except Exception as exc:
                print(
                    "ERROR: Failed to write JSON report to {0}: {1}".format(
                        args.report_json, exc
                    ),
                    file=sys.stderr,
                )
                exit_code = 1
    except KeyboardInterrupt:
        sys.stdout.write("\n")
        sys.stdout.flush()
        print("Interrupted. Cleanup or report writing may be incomplete.")
        return 130

    return exit_code
