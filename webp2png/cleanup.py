"""Cleanup of original source files after conversion."""

from pathlib import Path
from typing import Iterable, List, NamedTuple, Sequence


class CleanupFailure(NamedTuple):
    path: Path
    error: str


class CleanupResult(NamedTuple):
    mode: str
    removed_sources: List[Path]
    removed_empty_dirs: int
    failed: List[CleanupFailure]


def determine_cleanup_mode(
    delete_originals: bool,
    cleanup_converted: bool,
    dry_run: bool,
) -> str:
    if dry_run or not delete_originals:
        return "none"
    if cleanup_converted:
        return "converted-only"
    return "on-success"


def remove_empty_ancestors(input_root: Path, sources: Iterable[Path]) -> int:
    """Remove directories that became empty after source files were deleted."""
    candidates = set()
    for src in sources:
        try:
            current = src.parent.relative_to(input_root)
        except ValueError:
            continue
        while current != Path("."):
            candidates.add(input_root / current)
            current = current.parent

    removed_dirs = 0
    # Deepest folders first so parents can become empty in the same pass.
    for folder in sorted(candidates, key=lambda p: len(p.parts), reverse=True):
        try:
            folder.rmdir()
            removed_dirs += 1
        except OSError:
            # Not empty, already removed, or not removable: leave it alone.
            pass
    return removed_dirs


def cleanup_originals(
    input_path: Path,
    converted_sources: Sequence[Path],
    mode: str,
    has_failures: bool = False,
) -> CleanupResult:
    """Remove successfully converted sources according to ``mode``.

    ``mode`` is "none", "on-success" (only when the whole run had no
    failures), or "converted-only" (even when other files failed).
    Skipped and failed sources are never passed in and never removed.
    """
    if mode not in ("none", "on-success", "converted-only"):
        raise ValueError("unknown cleanup mode: {0}".format(mode))
    if mode == "none" or not converted_sources:
        return CleanupResult(
            mode=mode,
            removed_sources=[],
            removed_empty_dirs=0,
            failed=[],
        )
    if mode == "on-success" and has_failures:
        return CleanupResult(
            mode=mode,
            removed_sources=[],
            removed_empty_dirs=0,
            failed=[],
        )

    removed_sources: List[Path] = []
    failed: List[CleanupFailure] = []
    for source in converted_sources:
        try:
            if source.exists():
                source.unlink()
                removed_sources.append(source)
        except OSError as exc:
            failed.append(
                CleanupFailure(source, str(exc) or exc.__class__.__name__)
            )

    removed_empty_dirs = 0
    if input_path.is_dir():
        removed_empty_dirs = remove_empty_ancestors(input_path, removed_sources)

    return CleanupResult(
        mode=mode,
        removed_sources=removed_sources,
        removed_empty_dirs=removed_empty_dirs,
        failed=failed,
    )
