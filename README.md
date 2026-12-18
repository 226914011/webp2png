# WebP to PNG Batch Converter

[![CI](https://github.com/226914011/webp2png/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/226914011/webp2png/actions/workflows/ci.yml)

English | [繁體中文](README.zh-TW.md)

Version 2.0.2

A small Python tool that converts `.webp` images to `.png` in bulk. It accepts a
single file or a folder tree, converts in parallel, reports progress and ships
with a double-click-friendly Windows launcher.

> **Default cleanup restored in 2.0.1:** original `.webp` files are removed
> after a fully successful run, as in the previous single-script version (2.0.0
> briefly kept originals by default). Use `--keep` to keep originals, or
> `--cleanup-converted` to remove successfully converted originals even when
> other files fail. See
> [Upgrading from the previous single-script version](#upgrading-from-the-previous-single-script-version).

## Features

- Single-file or folder input; folder input can be searched recursively with `-r`
- Parallel conversion with `--workers N` (default: up to 8 workers, never more
  than the CPU count); `--executor {auto,threads,processes}` selects automatic,
  thread-pool or process-pool conversion
- Live progress bar on interactive terminals with `done/total`, percent, speed
  (files/s) and ETA, plus per-file status lines; `-q/--quiet` and
  `--progress-interval S` tune the output
- Preserves transparency (RGBA output) while keeping opaque images RGB so PNG
  files stay smaller
- Applies EXIF orientation and writes each PNG atomically (temporary file, then
  replace), so a failed save never leaves a truncated PNG
- Skips existing PNGs by default; `--overwrite` replaces them
- Output in place, to a custom folder, or to an automatic `<name>_output` sibling
  folder
- Safe cleanup on by default: successfully converted `.webp` originals are
  removed after a fully successful run (zero conversion failures), matching the
  original single-script behavior. Skipped or failed sources are never removed,
  and the input root folder is never deleted. Use `--keep` to keep originals, or
  `--cleanup-converted` to remove converted originals even when other files fail
- `--dry-run` previews a run without writing or deleting anything
- `--report-json PATH` writes a machine-readable JSON report of the run
- Animated WebP files are converted from their first frame, with a warning
- Unicode-safe console output on legacy code pages; non-TTY output is plain text
  with no carriage returns
- Supports UNC / network paths, processes files in a deterministic order, and
  uses clear exit codes
- Automated tests and GitHub Actions CI on Windows and Ubuntu

## Files

| Path | Purpose |
| --- | --- |
| `webp_to_png_batch.py` | Thin executable entry point (keeps the old command name); delegates to the `webp2png` package |
| `webp2png/` | Implementation package: `__init__.py` (version and `main`), `__main__.py` (`python -m webp2png`), `cli.py` (argument parsing, orchestration, summaries), `converter.py` (file discovery, target paths, conversion, executor selection), `cleanup.py` (source cleanup), `progress.py` (progress and status output), `report.py` (JSON report) |
| `webp_to_png_launcher.bat` | Windows launcher (double-click friendly) |
| `requirements.txt` | Python dependency (`Pillow>=9.0.0`) |
| `tests/` | Unit tests (`test_webp_to_png.py`, plus Windows-only `test_launcher.py`) |
| `.github/workflows/ci.yml` | GitHub Actions CI workflow |
| `README.md` | English documentation |
| `README.zh-TW.md` | Traditional Chinese documentation |
| `CHANGELOG.md` | Release history |
| `LICENSE` | MIT license |

The launcher uses `img/` next to itself as the default input folder and creates
it automatically when missing.

## Requirements and installation

- Python 3.7 or newer
- Pillow 9.0.0 or newer (see `requirements.txt`)

Install the dependency once:

```bat
py -3 -m pip install -r requirements.txt
```

If the `py` launcher is not available, use `python` instead of `py -3`.

## Quick start

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4
```

This converts every `.webp` under `D:\photos\webp` (including subfolders) to a
`.png` next to the source and **removes the successfully converted originals**
after a fully successful run. To keep the originals instead:

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4 --keep
```

Originals are only removed when the whole run has zero conversion failures;
skipped and failed sources are always kept.

The same command-line interface is available as a module when run from the
repository root (or with the repository on `PYTHONPATH`):

```bat
py -3 -m webp2png "D:\photos\webp" -r --workers 4
```

`py -3 webp_to_png_batch.py --help` lists every option, and `--version` prints
`webp_to_png_batch.py 2.0.2`.

## Upgrading from the previous single-script version

- **Default cleanup is restored (2.0.1).** The previous single-script version
  removed converted `.webp` sources after a fully successful run. 2.0.1
  restores that behavior: originals are removed by default when the run has
  zero failures (2.0.0 briefly made cleanup opt-in and kept originals by
  default). Only successfully converted sources are removed; skipped and failed
  sources are never removed, and the input root folder is never deleted.
- `--keep` keeps originals. It is no longer deprecated and prints no warning
  (2.0.0 treated it as a deprecated no-op). It cannot be combined with
  `--delete-originals` or `--cleanup-converted` (exit code 2).
- `--cleanup-converted` now works on its own (it no longer requires
  `--delete-originals`) and removes every successfully converted source even
  when other files failed. It cannot be combined with `--keep`.
- `--delete-originals` is now a deprecated no-op alias because deletion is the
  default; it prints
  `WARNING: --delete-originals is deprecated; originals are removed by default.`
  to stderr. It cannot be combined with `--keep` and can be combined with
  `--cleanup-converted`.
- New options: `--executor`, `-q/--quiet`, `--report-json PATH` and `--version`.
- `--workers 0` (the default) now resolves to at most 8 workers and never more
  than the CPU count; the previous single-script version used the full CPU
  count. An explicit `--workers N` is still honored. Both are capped by the
  number of conversion jobs.
- Progress output changed: the live bar is shown only on a TTY; redirected or
  piped output gets plain per-file status lines without carriage returns.
  Failures and warnings go to stderr, including the `Failed conversions (N):`
  summary.
- Launcher: position 4 is now a cleanup mode. Empty, `delete` and
  `delete-originals` use the default (delete converted originals after a fully
  successful run); `keep`, `1` and `true` pass `--keep`; `cleanup` passes
  `--cleanup-converted`; an unknown value prints a warning and keeps originals.
- The implementation moved into the `webp2png` package. `webp_to_png_batch.py`
  is now a thin entry point with the same command-line interface.
- 2.0.2: the Windows launcher honours the `WEBP2PNG_PYTHON` environment
  variable (full path to a `python.exe`) before choosing between `py -3` and
  `python`; CI runs Python 3.8 on `ubuntu-22.04` and uses current
  `actions/checkout` and `actions/setup-python` releases.

## Launcher usage (Windows)

```bat
webp_to_png_launcher.bat [input] [output|outdir] [workers] [cleanup] [progress-interval] [extra args...]
```

The launcher always converts recursively and forwards the arguments below to
`webp_to_png_batch.py`.

| Position | Meaning |
| --- | --- |
| 1 | Input folder. Defaults to `img` next to the launcher, which is created automatically. |
| 2 | Output folder, `outdir` for `<input>_output`, or empty/omitted for in-place output. |
| 3 | Worker count. `0` (the default) uses up to 8 workers, never more than the CPU count; an explicit value is honored. Capped by the number of conversion jobs. |
| 4 | Cleanup mode: empty / `delete` / `delete-originals` = delete converted originals after a fully successful run (the default; no cleanup flag is passed); `keep` / `1` / `true` = keep originals (`--keep`); `cleanup` = delete converted originals even when other files fail (`--cleanup-converted`); an unknown value prints a warning and keeps originals. |
| 5 | Progress redraw interval in seconds, e.g. `0.5`. |
| 6+ | Extra arguments forwarded to `webp_to_png_batch.py`, e.g. `--overwrite --optimize --report-json "D:\reports\run.json"`. |

Use an empty pair of quotes (`""`) to skip a positional argument you do not
need. For example, to keep originals without setting an output folder:
`webp_to_png_launcher.bat "D:\photos\webp" "" 4 keep`.

Set the environment variable `NO_PAUSE=1` to skip the final pause. Set
`WEBP2PNG_PYTHON` to the full path of a Python interpreter (for example a
virtual environment's `python.exe`) to make the launcher use it instead of
`py -3` / `python` on PATH. Run `webp_to_png_launcher.bat --help` (or `-h` /
`/?`) as the first argument to print a short usage summary.

### Examples

Convert the default `img` folder (double-click, or run with no arguments). PNGs
are written next to the sources, and successfully converted originals are
removed after a fully successful run (the default):

```bat
webp_to_png_launcher.bat
```

Convert a folder recursively in place (originals are removed after a fully
successful run):

```bat
webp_to_png_launcher.bat "D:\photos\webp"
```

Convert a UNC folder to a custom output folder with 4 workers. Successfully
converted originals in the input folder are removed after a fully successful
run unless you pass `keep`:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4
```

Convert to the automatic sibling folder `MasterFolder_output`:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir
```

Keep originals instead:

```bat
webp_to_png_launcher.bat "D:\photos\webp" "" 4 keep
```

Delete every converted original even if some files fail (passes
`--cleanup-converted`):

```bat
webp_to_png_launcher.bat "D:\photos\webp" "" 4 cleanup
```

Keep originals, set the progress interval and forward extra flags:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir 4 keep 0.5 --overwrite --optimize
```

Preview a run without changing any files:

```bat
webp_to_png_launcher.bat "D:\photos\webp" outdir 4 keep 0.5 --dry-run
```

## Direct Python usage

```bat
py -3 webp_to_png_batch.py [options] INPUT
py -3 -m webp2png [options] INPUT
```

`INPUT` is a single `.webp` file or a folder containing `.webp` files.

| Option | Description |
| --- | --- |
| `-o PATH`, `--output PATH` | Output file or folder. For a single-file input it can be a target `.png` file or a folder; for folder input it must be a folder. Cannot be combined with `--outdir`. |
| `-r`, `--recursive` | Also search subfolders when the input is a folder. |
| `--overwrite` | Replace existing PNGs. |
| `--dry-run` | Show what would be converted without writing PNGs or deleting originals. |
| `--optimize` | Enable PNG optimization (smaller files, slower). |
| `--compress-level 0-9` | PNG compression level (0 = fast, 9 = smallest). Default: `6`. |
| `--workers N` | Number of files to convert at the same time. `0` (default) resolves to at most 8 workers and never more than the CPU count; an explicit value is used as given. The result is capped by the number of conversion jobs. Must be 0 or greater. |
| `--outdir` | Write converted PNGs to a sibling folder named `<input folder>_output` (`<stem>_output` for a single file). Cannot be combined with `-o`. |
| `--keep` | Keep original `.webp` sources instead of deleting them. Cannot be combined with `--delete-originals` or `--cleanup-converted`. |
| `--progress-interval S` | Minimum seconds between progress redraws. Default: `0.1`. Must be 0 or greater. |
| `--delete-originals` | **Deprecated** no-op alias: originals are removed by default. Prints a deprecation warning to stderr. Cannot be combined with `--keep`; can be combined with `--cleanup-converted`. |
| `--cleanup-converted` | Remove every successfully converted source even if other files failed. Works on its own (no `--delete-originals` needed). Cannot be combined with `--keep`. |
| `--executor {auto,threads,processes}` | Conversion executor. Default: `auto`, which runs inline for a single effective worker and otherwise picks threads or processes based on the batch. See [Executors](#executors). |
| `-q`, `--quiet` | Suppress the live progress bar and per-file `OK`/`SKIP`/`DRY-RUN` lines. The final summary, failure summary, warnings and cleanup result are still printed. |
| `--report-json PATH` | Write a JSON report of the run to `PATH`; parent folders are created. |
| `--version` | Print `webp_to_png_batch.py 2.0.2` and exit. |
| `-h`, `--help` | Show help and exit. |

Invalid combinations and parser errors exit with code 2: `--outdir` together
with `-o`, `--keep` together with `--delete-originals` or
`--cleanup-converted`, a negative `--workers` or `--progress-interval`, a
`--compress-level` outside 0-9, or an unknown `--executor` value.

### Executors

The worker count is resolved before an executor is chosen:

- `--workers N` with `N > 0` is used as given.
- `--workers 0` (the default) resolves to `min(8, CPU count)` workers, so at
  most 8 workers and never more than the CPU count.
- Either way, the worker count is capped by the number of pending conversion
  jobs.

`--executor` then selects how those workers run:

- `--executor auto` (default):
  - If the resolved worker count is 1 (for example a single conversion job, or
    `--workers 1`), files are converted inline, one at a time, without starting
    a pool.
  - Otherwise, `processes` is used when there are at least 48 pending
    conversion jobs **or** the pending source files total at least 15 MiB
    (15 × 1024 × 1024 bytes). In all other cases `threads` is used.
  - When `auto` selects `threads` and there are fewer than 16 pending jobs, the
    worker count is additionally capped at 4.
- `--executor threads` always uses a thread pool (no 4-worker cap).
- `--executor processes` always uses a process pool.

The thresholds are based on the benchmark summarized under
[Performance notes](#performance-notes): thread pools are fastest for small
batches, while process pools win on larger batches once their startup cost is
amortized.

### Examples

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4
py -3 webp_to_png_batch.py "D:\photos\webp" -r --keep
py -3 webp_to_png_batch.py "D:\photos\webp" -r --outdir --workers 4 --keep --progress-interval 0.5
py -3 webp_to_png_batch.py "D:\photos\webp" -r -o "D:\photos\png" --dry-run
py -3 webp_to_png_batch.py "D:\photos\webp" -r --cleanup-converted --report-json "D:\reports\webp-run.json"
py -3 webp_to_png_batch.py "D:\photos\webp" -r --delete-originals
py -3 webp_to_png_batch.py "D:\photos\webp\one.webp" --optimize --compress-level 9
py -3 webp_to_png_batch.py "D:\photos\webp" -r --executor threads -q
py -3 -m webp2png "D:\photos\webp" -r --dry-run
```

## Behaviour details

### Output layout

- **In-place** (no `-o` and no `--outdir`): `<source>.png` is written next to
  the source `.webp`.
- **Folder input** with `-o OUT` or `--outdir`: the folder structure of the
  input is preserved under the output root.
- **Single-file input** with `-o FILE.png`: writes exactly that file. With `-o`
  set to a folder (any value not ending in `.png`), the PNG is written inside it
  as `<stem>.png`.
- `--outdir` derives `<input folder>_output` next to the input folder, or
  `<stem>_output` next to a single-file input.
- Output folders are created as needed when a PNG is written.
- A folder output (folder input, or `--outdir` for any input) that already
  exists as a file is an error and exits with code 2. A single-file input whose
  explicit `-o` value ends in `.png` and is an existing directory is also an
  error with exit code 2.
- Output-path validation runs even when no `.webp` files are found: a folder
  with no WebP files plus `-o <existing file>` still exits with code 2 instead
  of printing `No .webp files found.` and exiting 0.
- If the target of an individual file is an existing directory, that file fails
  with `destination is a directory: <target>` and the run exits with code 1.
  The directory is never removed or replaced, even with `--overwrite`.

### Skip and overwrite

Existing PNGs are skipped by default and the corresponding `.webp` source is
never deleted. With `--overwrite`, the PNG is replaced and the converted source
becomes eligible for the usual cleanup (removed after a fully successful run
unless `--keep` or `--dry-run` applies).

### Cleanup safety

Successfully converted `.webp` originals are removed by default after all
conversions finish, but only when the whole run has zero failures (the same
default as the previous single-script version). Use `--keep` to keep originals,
or add `--cleanup-converted` to remove successfully converted originals even
when other files failed. Only sources that were converted successfully can be
removed.

| Options | Report `cleanup.mode` | What is removed |
| --- | --- | --- |
| none (default), or `--delete-originals` (deprecated no-op) | `on-success` | Successfully converted sources, only when the run had zero failures |
| `--cleanup-converted` (with or without `--delete-originals`) | `converted-only` | Successfully converted sources, even when other files failed |
| `--keep` | `none` | Nothing |
| Any of the above with `--dry-run` | `none` | Nothing (no PNGs are written either) |

- A source whose PNG was skipped or whose conversion failed is never removed.
- With the default policy, a single failed conversion prevents all source
  removal for the run. With `--cleanup-converted`, successful conversions are
  still removed when other files fail.
- After sources are removed, ancestor folders inside the input folder that
  became empty are removed as well. The input root folder itself is never
  removed. This also applies to single-file input, where the source can be
  removed but its folder is not.
- `--dry-run` never deletes anything.
- If removing a source fails, the run prints
  `ERROR: Failed to remove source file: <path> (<error>)` to stderr, still
  reports the cleanup result, and exits with code 1.
- Cleanup messages: a dry run prints
  `Dry run: original source removal skipped.`; `--keep` prints
  `Original sources kept because --keep was provided.`; when the default policy
  skips removal because of failures it prints
  `Original sources not removed because conversion had failures.` When cleanup
  runs it prints
  `Source cleanup result: removed_webp=..., removed_empty_dirs=..., failed=...`
  (or `No converted source files to remove.` when there was nothing to remove).
  Folder input also prints `Kept input root folder: <input>`.

### Dry run

`--dry-run` reports each source as `DRY-RUN: <source> -> <target>` without
writing PNGs or deleting anything. The final output is
`Done. converted=0, skipped=..., failed=...`, followed by
`Dry run: N file(s) would be converted.` It also prints
`Dry run: original source removal skipped.` The cleanup mode in a JSON report
is `none` for dry runs.

### Progress and output streams

- On an interactive terminal (TTY), a live progress bar shows `done/total`,
  percent, speed (`f/s`) and ETA. `--progress-interval S` sets the minimum time
  between redraws (default 0.1 s; raise it if the terminal flickers).
- Only actual conversion jobs count toward the bar, speed and ETA. Files that
  are skipped, or that would be converted in a dry run, are reported as status
  lines before the bar starts. When there are no conversion jobs, no bar is
  shown.
- Per-file status lines: `OK: <source> -> <target>`, `SKIP (exists): <target>`
  and `DRY-RUN: <source> -> <target>` on stdout; failures print
  `FAIL: <source> (<error>)` on stderr.
- On a non-TTY stdout (pipe, redirection, CI log), no progress bar and no
  carriage returns are written: only plain status lines with LF line endings.
  The final summary is still printed.
- Failures and warnings go to stderr. After conversion, the failure summary
  `Failed conversions (N):` is printed on stderr, followed by one line
  `<source>: <error>` per failure.
- `-q/--quiet` suppresses the progress bar and the per-file
  `OK`/`SKIP`/`DRY-RUN` lines, but keeps the final summary, `FAIL:` lines,
  warnings, the failure summary and the cleanup result.
- Final summary on stdout:
  `Done. converted=..., skipped=..., failed=...`. In a dry run it is followed by
  `Dry run: N file(s) would be converted.`
- Output streams are reconfigured with `errors="replace"` so file names that
  the console code page cannot encode no longer break output on legacy systems;
  the actual file operations still use the real Unicode paths.

### Image handling and warnings

- Transparency is preserved: images with alpha are saved as RGBA; opaque images
  are saved as RGB, which keeps their PNGs smaller than forcing RGBA.
- EXIF orientation is applied to the pixels before saving.
- Each PNG is written atomically: the image is saved to a temporary file in the
  target folder and then moved into place, so a failed save never leaves a
  truncated PNG at the destination.
- Animated WebP files are converted from their first frame only, and a warning
  is printed to stderr:
  `WARNING: <source> is an animated WebP (N frames); only the first frame was converted.`
- A file that cannot be converted does not stop the batch: it is listed under
  `Failed conversions (N):`, counted as failed, and the run exits with code 1.

### JSON report (`--report-json PATH`)

The report is written atomically (UTF-8 JSON; temporary file, then replace)
after conversion and cleanup finish. Missing parent folders are created.

It is written on normal completion, including:

- successful runs, and runs with failed conversions or failed source removals
  (exit code 1);
- dry runs;
- runs where every file was skipped;
- runs where every file failed;

as long as at least one `.webp` source was found.

It is **not** written when:

- the input path does not exist (exit code 2);
- no `.webp` files were found (exit code 0);
- the command-line arguments are invalid or an option combination is rejected
  (exit code 2);
- the output path is rejected during validation (exit code 2);
- Pillow is missing (exit code 1);
- `--help` or `--version` is used (exit code 0);
- the run is interrupted with Ctrl+C (exit code 130).

If writing the report fails, the run prints
`ERROR: Failed to write JSON report to <path>: <error>` to stderr and exits with
code 1. Conversions and cleanup have already happened at that point.

Top-level fields:

| Field | Type | Description |
| --- | --- | --- |
| `version` | string | `"2.0.2"` for this release. |
| `started_at`, `finished_at` | string | ISO 8601 local time with UTC offset, e.g. `2026-12-16T10:00:00.123456+08:00`. |
| `input` | string | The input path as given. |
| `output` | string or `null` | The effective output path (including a path derived by `--outdir`), or `null` for in-place output. |
| `options` | object | `recursive`, `overwrite`, `dry_run`, `optimize`, `compress_level`, `workers`, `executor`. These are the raw command-line values: `workers: 0` means the default resolution (up to 8 workers, never more than the CPU count) and `executor` stays `"auto"` when automatic mode was requested. |
| `counts` | object | `total`, `converted`, `skipped`, `failed`, `would_convert`. `total = converted + skipped + failed + would_convert`; `would_convert` is the number of entries in `dry_run` and is `0` outside a dry run. |
| `converted` | array | Entries `{"source", "target"}` for successfully converted files. |
| `skipped` | array | Entries `{"source", "target"}` for files whose PNG already existed. |
| `dry_run` | array | Entries `{"source", "target"}` for files that would be converted in a dry run. |
| `failed` | array | Entries `{"source", "target", "error"}` for failed conversions. |
| `cleanup` | object | `mode`, `removed_sources`, `removed_empty_dirs`, `failed`. |

`cleanup` details:

- `mode` is the cleanup **policy**, not whether files were actually removed:
  `"on-success"` by default (also when the run had failures and nothing was
  removed, and when `--delete-originals` is supplied since it is a no-op);
  `"converted-only"` for `--cleanup-converted` (with or without
  `--delete-originals`); `"none"` for `--keep` or any `--dry-run`.
- `removed_sources` lists only the source files that were actually removed.
- `removed_empty_dirs` is the number of empty folders removed.
- `failed` lists `{"path", "error"}` entries for source files that could not be
  removed.

Lists are sorted: `converted`, `skipped`, `dry_run` and `failed` by `source`;
`cleanup.removed_sources` by path; `cleanup.failed` by `path`. Paths use the
platform's native separators (`\` on Windows).

Example report (default cleanup, one conversion, one PNG skipped because it
already existed):

```json
{
  "version": "2.0.2",
  "started_at": "2026-12-16T10:00:00.123456+08:00",
  "finished_at": "2026-12-16T10:00:02.456789+08:00",
  "input": "D:\\photos\\webp",
  "output": null,
  "options": {
    "recursive": true,
    "overwrite": false,
    "dry_run": false,
    "optimize": false,
    "compress_level": 6,
    "workers": 4,
    "executor": "auto"
  },
  "counts": {
    "total": 2,
    "converted": 1,
    "skipped": 1,
    "failed": 0,
    "would_convert": 0
  },
  "converted": [
    {
      "source": "D:\\photos\\webp\\a.webp",
      "target": "D:\\photos\\webp\\a.png"
    }
  ],
  "skipped": [
    {
      "source": "D:\\photos\\webp\\b.webp",
      "target": "D:\\photos\\webp\\b.png"
    }
  ],
  "dry_run": [],
  "failed": [],
  "cleanup": {
    "mode": "on-success",
    "removed_sources": [
      "D:\\photos\\webp\\a.webp"
    ],
    "removed_empty_dirs": 0,
    "failed": []
  }
}
```

### Interrupting a run

Pressing Ctrl+C exits with code 130. The message depends on when it happens:

- During conversion: prints
  `Interrupted. No original source files were removed.` No cleanup runs and no
  JSON report is written. PNGs that already finished stay in place. Queued
  conversions are cancelled, but process-pool workers that are already
  converting a file are not force-killed and may still finish that file.
- During cleanup or report writing (after conversions have finished): prints
  `Interrupted. Cleanup or report writing may be incomplete.` Some originals
  may already have been removed, and no JSON report is written.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success: all conversions succeeded (including when every file was skipped or `No .webp files found.`), no source removal failed, and the report (if requested) was written. |
| `1` | At least one conversion failed, at least one source removal failed, Pillow is missing, or the JSON report could not be written. |
| `2` | Input not found, invalid arguments or option combinations, or an invalid output path (output-path validation also runs when no `.webp` files are found). |
| `130` | Interrupted by the user (Ctrl+C), during conversion, cleanup, or report writing. |

## Performance notes

- `--workers 0` (the default) caps automatic parallel workers at 8, even on
  machines with more cores; pass a larger explicit `--workers N` if you want
  more parallelism.
- The `--executor auto` thresholds are benchmark-driven. On a 6-core /
  12-thread Windows machine with Python 3.7.8 and Pillow 9.5, threads were
  fastest for small batches, processes were about 23% faster at 100 mixed
  images, and process-pool startup added roughly 0.3-0.7 s, which made
  processes slower for small batches. That is why `auto` uses threads for small
  batches and switches to processes at 48 or more pending jobs or 15 MiB or
  more of pending source files.
- For slow network shares, 2 to 4 workers usually perform better than many
  workers.
- `--optimize` produces smaller PNGs but takes longer, especially with many
  workers.
- Opaque images are saved as RGB instead of RGBA to reduce file size.

## Limitations

- Animated WebP files are converted from their first frame only.
- Converting WebP to PNG usually increases file size because PNG is lossless.

## Tests

```bat
py -3 -m unittest discover -s tests -v
```

The tests use temporary folders and require Pillow. `tests/test_webp_to_png.py`
covers the converter, CLI, progress display, cleanup, JSON reports and
validation. `tests/test_launcher.py` covers the Windows launcher and is skipped
on non-Windows systems. GitHub Actions runs the same test command on Windows
with Python 3.8, 3.10 and 3.12, and on Ubuntu with Python 3.10 and 3.12 plus
Python 3.8 on `ubuntu-22.04`; see
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 226914011.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for release history.
