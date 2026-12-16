# WebP to PNG Batch Converter

English | [繁體中文](README.zh-TW.md)

A small Python tool that converts `.webp` images to `.png` in bulk. It works on a
single file or a folder tree and includes a double-click Windows launcher.

## Features

- Single file or folder input, recursive with `-r`
- Parallel conversion with `--workers`
- Overall progress bar with `done/total`, percent, speed (files/s) and ETA, plus
  per-file status lines
- Preserves transparency (RGBA output) while keeping opaque images as RGB so
  PNG files stay smaller
- Honours EXIF orientation and writes each PNG atomically (temporary file then
  replace), so a failed save never leaves a truncated PNG
- Skips existing PNGs by default; use `--overwrite` to replace them
- Output in-place, to a custom folder, or to an automatic `<name>_output` folder
- Safe cleanup: only successfully converted WebP originals are removed, and
  only when the whole run has zero failures. Skipped or failed sources are kept,
  and the input root folder is never deleted
- Dry-run mode to preview actions
- Supports UNC / network paths such as `\\SERVER\Share\Photos\MasterFolder`
- Deterministic file order and clear exit codes

## Files

| File | Purpose |
| --- | --- |
| `webp_to_png_batch.py` | Main Python converter |
| `webp_to_png_launcher.bat` | Windows launcher (double-click friendly) |
| `requirements.txt` | Python dependencies (Pillow) |
| `README.md` | English documentation |
| `README.zh-TW.md` | Traditional Chinese documentation |
| `tests/` | Automated tests |

The launcher uses `img/` next to itself as the default input folder and creates
it automatically when missing.

## Install

Python 3.7 or newer is required. Install the dependency once:

```bat
py -3 -m pip install -r requirements.txt
```

When the `py` launcher is not available, use `python` instead of `py -3`.

## Launcher usage

```bat
webp_to_png_launcher.bat [input] [output|outdir] [workers] [keep] [progress-interval] [extra args...]
```

| Position | Meaning |
| --- | --- |
| 1 | Input folder. Defaults to `img` next to the launcher. |
| 2 | Output folder, `outdir` for `<input>_output`, or empty for in-place. |
| 3 | Worker count (`0` = CPU count). |
| 4 | `keep`, `1`, or `true` keeps originals. |
| 5 | Progress redraw interval in seconds, e.g. `0.5`. |
| 6+ | Extra arguments forwarded to the Python script, e.g. `--overwrite --optimize`. |

Set the environment variable `NO_PAUSE=1` to skip the final pause.

### Examples

Convert `.webp` files in the default `img` folder (double-click, or run with no
arguments). PNGs are written next to the source files and successfully
converted WebP originals are removed:

```bat
webp_to_png_launcher.bat
```

Convert a folder recursively, in-place:

```bat
webp_to_png_launcher.bat "D:\photos\webp"
```

Convert a UNC folder to a custom output folder with 4 workers:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4
```

Convert to the automatic sibling folder `MasterFolder_output`:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir
```

Keep originals and forward extra flags:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir 4 keep 0.5 --overwrite --optimize
```

## Direct Python usage

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4
```

Useful options:

| Option | Description |
| --- | --- |
| `-o`, `--output PATH` | Output file or folder. |
| `-r`, `--recursive` | Include subfolders when input is a folder. |
| `--workers N` | Number of parallel workers. `0` (default) uses the CPU count. |
| `--outdir` | Write to a sibling folder named `<input>_output`. Cannot be combined with `-o`. |
| `--overwrite` | Replace existing PNGs. |
| `--dry-run` | Preview conversions without writing or deleting files. |
| `--optimize` | Enable PNG optimization (smaller files, slower). |
| `--compress-level 0-9` | PNG compression level. Default: `6`. |
| `--keep` | Keep originals after a successful run. |
| `--progress-interval S` | Minimum seconds between progress redraws. Default: `0.1`. |

Examples:

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --outdir --workers 4
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4 --keep --progress-interval 0.5
py -3 webp_to_png_batch.py "D:\photos\webp\one.webp" --optimize
py -3 webp_to_png_batch.py "D:\photos\webp" -r -o "D:\photos\png" --dry-run
```

## Behaviour details

### Output layout

- In-place (no output path): `<source>.png` next to the source WebP.
- Folder input with `-o OUT` or `--outdir`: the folder structure is preserved
  under the output root.
- Single-file input with `-o FILE.png`: writes exactly that file. If `-o` is a
  folder (or an existing directory name without `.png`), the PNG is placed
  inside it as `<stem>.png`.
- `--outdir` derives `<input folder>_output` (or `<file stem>_output` for a
  single file) next to the input.

### Skip and overwrite

Existing PNGs are skipped by default and the corresponding `.webp` source is
kept. With `--overwrite`, the PNG is replaced and the converted source becomes
eligible for cleanup.

### Cleanup safety

By default originals are removed only when conversion finishes with zero
failures:

- Only WebP files that were actually converted successfully are removed.
- A skipped source (because its PNG already existed) is kept.
- If any conversion fails, no originals are removed and the exit code is `1`.
- Child folders that became empty because of this cleanup are removed, but the
  input root folder is never removed.
- `--keep` disables cleanup, and `--dry-run` never writes or removes anything.

### Progress

The progress bar updates after each file-level result and includes `done/total`,
percent, speed and ETA. If the terminal flickers, increase
`--progress-interval` (for example `0.5` or `1.0`).

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | At least one conversion or cleanup failure |
| `2` | Input not found or invalid arguments |
| `130` | Interrupted by the user |

## Performance notes

- For slow network shares, 2 to 4 workers usually perform better than many
  workers.
- `--optimize` produces smaller PNGs but takes longer, especially with many
  workers.
- Opaque images are saved as RGB instead of RGBA to reduce file size.

## Limitations

- Animated WebP files are converted from their first frame only.
- Converting WebP to PNG normally increases file size because PNG is lossless.

## Tests

```bat
py -3 -m unittest discover -s tests -v
```

The tests use temporary folders and require Pillow to be installed.
