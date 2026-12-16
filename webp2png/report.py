"""JSON report generation for conversion runs."""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__
from .cleanup import CleanupResult
from .converter import ConversionSummary


def _format_time(moment: datetime) -> str:
    if moment.tzinfo is None:
        moment = moment.astimezone()
    return moment.isoformat()


def _entries(items: List[Any]) -> List[Dict[str, str]]:
    return [
        {"source": str(item.source), "target": str(item.target)}
        for item in sorted(items, key=lambda entry: str(entry.source))
    ]


def build_report(
    started_at: datetime,
    finished_at: datetime,
    input_path: Path,
    output_path: Optional[Path],
    options: Dict[str, Any],
    summary: ConversionSummary,
    cleanup: CleanupResult,
) -> Dict[str, Any]:
    counts = {
        "total": summary.converted
        + summary.skipped
        + summary.failed
        + summary.dry_run,
        "converted": summary.converted,
        "skipped": summary.skipped,
        "failed": summary.failed,
        "would_convert": summary.dry_run,
    }
    failed = [
        {
            "source": str(item.source),
            "target": str(item.target),
            "error": item.error,
        }
        for item in sorted(summary.failed_items, key=lambda entry: str(entry.source))
    ]
    cleanup_failed = [
        {"path": str(item.path), "error": item.error}
        for item in sorted(cleanup.failed, key=lambda entry: str(entry.path))
    ]
    return {
        "version": __version__,
        "started_at": _format_time(started_at),
        "finished_at": _format_time(finished_at),
        "input": str(input_path),
        "output": None if output_path is None else str(output_path),
        "options": options,
        "counts": counts,
        "converted": _entries(summary.converted_items),
        "skipped": _entries(summary.skipped_items),
        "dry_run": _entries(summary.dry_run_items),
        "failed": failed,
        "cleanup": {
            "mode": cleanup.mode,
            "removed_sources": sorted(
                (str(path) for path in cleanup.removed_sources)
            ),
            "removed_empty_dirs": cleanup.removed_empty_dirs,
            "failed": cleanup_failed,
        },
    }


def write_report(path: Path, report: Dict[str, Any]) -> None:
    """Write ``report`` atomically as UTF-8 JSON, creating parent folders."""
    path = Path(path)
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    fd, temp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
        os.replace(temp_name, str(path))
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
