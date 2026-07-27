# WebP to PNG Batch Tool Guide

## What it does

This tool converts `.webp` images to `.png` in bulk. It supports:

- Single files or whole folders
- Recursive conversion through subfolders
- Skipping existing PNG files by default
- Optional parallel processing for faster large batches
- An overall progress bar that shows `done/total`, percent, speed (files/s), and ETA while file-level status lines still appear
- UNC or network paths such as `\\SERVER\Share\Photos\MasterFolder`

## Files

- `webp_to_png_batch.py` - main Python converter
- `webp_to_png_launcher.bat` - double-click launcher
- `input/` - default local input folder for the launcher

## Install

Install the dependency once:

```bat
py -3 -m pip install -r requirements.txt
```

## Recommended usage

### 1. Double-click launcher with local folders

Place `.webp` files inside the `input` folder, then double-click the batch file.
By default, PNG files are created in-place next to each source file.

### 2. Convert a remote folder

Use the launcher with a UNC path:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder"
```

That scans all subfolders recursively and writes PNGs to the default output folder unless you provide one.
That scans all subfolders recursively and writes PNGs in-place by default.

### 3. Convert remote folder to a custom output folder

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output"
```

### 4. Convert to automatic outdir folder

Use `outdir` as the second launcher argument:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir
```

For this input, output goes to:

```text
\\SERVER\Share\Photos\MasterFolder_output
```

### 5. Run with multiple workers

The third launcher argument controls parallel workers:

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4
```

A good starting point for network folders is 2 to 4 workers.

## No overwrite behavior

Existing PNG files are skipped by default. That means rerunning the tool will not replace images unless you explicitly use overwrite in the Python script.

## Direct Python usage

You can also run the converter directly:

```bat
py -3 webp_to_png_batch.py "\\SERVER\Share\Photos\MasterFolder" -r --workers 4
```

Useful options:

- `-r` / `--recursive` - include subfolders
- `--workers N` - process multiple files at the same time
- `--progress-interval S` - minimum seconds between progress bar redraws (higher = less flicker)
- `--outdir` - write converted PNG files to `<master_folder>_output`
- `--dry-run` - preview actions without writing files
- `--overwrite` - replace existing PNGs if you really want to
- `--keep` - keep original source file/folder after conversion (default is to remove originals when no failures)

Example with outdir mode:

```bat
py -3 webp_to_png_batch.py "\\SERVER\Share\Photos\MasterFolder" -r --outdir
```

Example with slower progress refresh to reduce flicker:

```bat
py -3 webp_to_png_batch.py "\\SERVER\Share\Photos\MasterFolder" -r --workers 4 --progress-interval 0.5
```

## Default Cleanup Behavior

By default, originals are removed only when conversion finishes with zero failures.

- Single-file input: removes the original `.webp` file.
- Folder input: removes original `.webp` source files and empty child folders.
- The master input root folder itself is always kept.

Use `--keep` to disable cleanup and keep originals.

Example with keep:

```bat
py -3 webp_to_png_batch.py "\\SERVER\Share\Photos\MasterFolder" -r --workers 4 --keep
```

Safety rules:

- Cleanup runs only when conversion finishes without failures.
- `--dry-run` never deletes folders.
- The input root folder is never removed by cleanup.

Launcher usage with keep (4th argument):

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4 keep
```

Launcher usage with progress throttle (5th argument):

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir 4 keep 0.5
```

## Notes

- If the network share is slow, fewer workers may perform better than many workers.
- The launcher creates the local `input` folder automatically if it is missing.
- The progress bar is updated after every file-level result with speed and ETA, using a stable redraw style to reduce terminal flashing.
- If flicker remains in your terminal, increase `--progress-interval` (for example `0.5` or `1.0`).
