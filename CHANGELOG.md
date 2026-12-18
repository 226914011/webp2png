# Changelog

All notable changes to this project are documented in this file, in English and
Traditional Chinese. This project follows [Semantic Versioning](https://semver.org/).

## Unreleased

No changes yet.

## 2.0.2 - 2026-12-19

### English

**Fixed**

- Windows launcher tests failed on GitHub Actions because the launcher selected
  the runner's `py -3` installation, which did not have Pillow installed, instead
  of the Python version selected by the workflow. The launcher now honours a new
  `WEBP2PNG_PYTHON` environment variable (full path to a `python.exe`; the
  default choice of `py -3` then `python` is unchanged), and the launcher tests
  pin it to the interpreter running the test suite.
- CI: the Python 3.8 job now uses `ubuntu-22.04` because `ubuntu-latest` no
  longer provides Python 3.8 builds; `actions/checkout` and
  `actions/setup-python` were updated to v7. The launcher help and comments
  mention `WEBP2PNG_PYTHON`.
- Version bump to 2.0.2: `--version` prints `webp_to_png_batch.py 2.0.2`, and
  the JSON report `version` is `"2.0.2"`.

### 繁體中文

**修正**

- Windows 啟動器測試在 GitHub Actions 上失敗，原因是啟動器選用了 runner 預裝的
  `py -3`（未安裝 Pillow），而非 workflow 選定的 Python 版本。啟動器現在支援新的
  `WEBP2PNG_PYTHON` 環境變數（指向 `python.exe` 的完整路徑；未設定時仍沿用先找
  `py -3`、再找 `python` 的預設行為），啟動器測試則固定使用執行測試的直譯器。
- CI：Python 3.8 工作改用 `ubuntu-22.04`，因為 `ubuntu-latest` 已不提供 Python
  3.8 的安裝版本；`actions/checkout` 與 `actions/setup-python` 升級至 v7。啟動器
  說明與註解也補上 `WEBP2PNG_PYTHON`。
- 版本更新為 2.0.2：`--version` 輸出 `webp_to_png_batch.py 2.0.2`，JSON 報告的
  `version` 為 `"2.0.2"`。

## 2.0.1 - 2026-12-16

### English

**Changed (restored behavior)**

- Default cleanup restored: successfully converted `.webp` originals are removed
  again after a fully successful run (zero conversion failures), matching the
  previous single-script version and including single-file input. 2.0.0 had
  briefly made cleanup opt-in and kept originals by default. Skipped and failed
  sources are never removed, the input root folder is never removed, empty
  ancestor folders of removed sources are removed, `--dry-run` never deletes,
  and a source-removal failure still exits with code 1.
- `--keep` is no longer deprecated and prints no warning. It keeps originals and
  cannot be combined with `--cleanup-converted` or `--delete-originals` (exit
  code 2). In 2.0.0 it was a deprecated no-op.
- `--cleanup-converted` no longer requires `--delete-originals`. It removes every
  successfully converted source even when other files failed and cannot be
  combined with `--keep`.
- `--delete-originals` is now a deprecated no-op alias because deletion is the
  default. It prints
  `WARNING: --delete-originals is deprecated; originals are removed by default.`
  to stderr, conflicts with `--keep`, and can be combined with
  `--cleanup-converted`.
- Launcher: position 4 mapping changed. Empty, `delete` and `delete-originals`
  use the default (delete converted originals after a fully successful run; no
  cleanup flag is passed); `keep`, `1` and `true` pass `--keep`; `cleanup` passes
  `--cleanup-converted`; an unknown value warns and keeps originals. (2.0.0
  passed `--delete-originals` / `--delete-originals --cleanup-converted`.)

**Report and messages**

- JSON report: schema unchanged. `cleanup.mode` is `"on-success"` by default
  (also when a failed run skipped removal, with `removed_sources: []`, and when
  the no-op `--delete-originals` is supplied), `"converted-only"` with
  `--cleanup-converted`, and `"none"` with `--keep` or `--dry-run`.
- Cleanup messages: a dry run prints `Dry run: original source removal skipped.`;
  `--keep` prints `Original sources kept because --keep was provided.`; a failed
  default run prints `Original sources not removed because conversion had
  failures.` The existing `Source cleanup result: ...`,
  `Kept input root folder: ...` and `No converted source files to remove.` lines
  are unchanged.
- Version bump to 2.0.1: `--version` prints `webp_to_png_batch.py 2.0.1`, and the
  JSON report `version` is `"2.0.1"`.
- Tests and docs updated for the restored default cleanup, the un-deprecated
  `--keep`, the standalone `--cleanup-converted`, the deprecated no-op
  `--delete-originals`, and the launcher mapping.

### 繁體中文

**變更（恢復原有行為）**

- 恢復預設清理：轉換成功的 `.webp` 原始檔會在整次執行完全成功（零轉換失敗）後
  再次被移除，與先前的單一指令碼版本相同，也包含單一檔案輸入。2.0.0 曾短暫改為
  必須明確啟用清理並預設保留原始檔。被跳過或失敗的原始檔一律不會被移除，輸入根
  資料夾永遠不會被移除，因移除原始檔而變空的上層資料夾會被移除，`--dry-run` 不會
  刪除任何東西，原始檔移除失敗仍會以結束代碼 1 結束。
- `--keep` 已不再棄用，也不會印出警告。它會保留原始檔，且不可與
  `--cleanup-converted` 或 `--delete-originals` 同時使用（結束代碼 2）。在 2.0.0
  中它曾是已棄用的無作用選項。
- `--cleanup-converted` 不再需要 `--delete-originals`。即使其他檔案失敗，仍會移除
  每個轉換成功的原始檔，且不可與 `--keep` 同時使用。
- `--delete-originals` 現在是因為預設就會刪除而保留的已棄用無作用別名。它會在標準
  錯誤輸出
  `WARNING: --delete-originals is deprecated; originals are removed by default.`，
  與 `--keep` 衝突，但可與 `--cleanup-converted` 一起使用。
- 啟動器：第 4 個位置參數的對應方式改變。空白、`delete` 與 `delete-originals`
  使用預設行為（整次執行完全成功後刪除轉換後的原始檔；不傳任何清理旗標）；
  `keep`、`1`、`true` 會傳入 `--keep`；`cleanup` 會傳入 `--cleanup-converted`；
  無法辨識的值會印出警告並保留原始檔。（2.0.0 曾傳入 `--delete-originals` /
  `--delete-originals --cleanup-converted`。）

**報告與訊息**

- JSON 報告：結構不變。`cleanup.mode` 預設為 `"on-success"`（即使執行失敗而略過
  移除、`removed_sources` 為 `[]`，或提供了無作用的 `--delete-originals`，也一樣）；
  使用 `--cleanup-converted` 時為 `"converted-only"`；使用 `--keep` 或 `--dry-run`
  時為 `"none"`。
- 清理訊息：試運行會輸出 `Dry run: original source removal skipped.`；`--keep`
  會輸出 `Original sources kept because --keep was provided.`；預設清理因轉換失敗
  而略過移除時會輸出
  `Original sources not removed because conversion had failures.`。既有的
  `Source cleanup result: ...`、`Kept input root folder: ...` 與
  `No converted source files to remove.` 不變。
- 版本更新為 2.0.1：`--version` 輸出 `webp_to_png_batch.py 2.0.1`，JSON 報告的
  `version` 為 `"2.0.1"`。
- 測試與文件已更新，涵蓋恢復的預設清理、不再棄用的 `--keep`、可單獨使用的
  `--cleanup-converted`、已棄用的無作用 `--delete-originals`，以及啟動器的對應
  方式。

## 2.0.0 - 2026-12-16

### English

**Breaking change**

- Originals are now **kept by default**. Previously, the single-script version
  removed successfully converted `.webp` sources after a run with zero
  failures. Cleanup is now opt-in:
  - `--delete-originals` removes successfully converted sources only when the
    whole run has zero failures.
  - `--cleanup-converted` (requires `--delete-originals`) also removes
    successfully converted sources when other files failed. Skipped and failed
    sources are never removed. The input root folder is never removed; empty
    ancestor folders of removed sources are.

**Added**

- Package split: the single script is now the `webp2png` package (`cli`,
  `converter`, `cleanup`, `progress`, `report`, `__main__`, `__init__`).
  `webp_to_png_batch.py` is a thin entry point, and `python -m webp2png` runs
  the same CLI.
- New CLI options: `--executor {auto,threads,processes}`, `-q/--quiet`,
  `--report-json PATH`, and `--version` (prints
  `webp_to_png_batch.py 2.0.0`).
- Adaptive executor with `--executor auto` (the default): when the resolved
  worker count is 1 (for example a single conversion job or `--workers 1`),
  files run inline sequentially; otherwise `auto` picks `threads` for small
  batches and `processes` when there are at least 48 pending conversion jobs or
  the pending source files total at least 15 MiB (15 * 1024 * 1024 bytes). In
  auto + threads mode with fewer than 16 pending jobs, the worker count is
  capped at 4. Explicit `--executor threads` and `--executor processes` are
  also available.
- New cleanup options: `--delete-originals` and `--cleanup-converted`.
- JSON run report, written atomically after conversion and cleanup on normal
  completion (including dry-run), with parent folders created. It covers the
  options, counts, per-file results and cleanup details.
- Warning on stderr when an animated WebP is converted from its first frame
  only, for example
  `WARNING: <source> is an animated WebP (N frames); only the first frame was converted.`
- Validation of invalid option combinations (exit code 2), such as `--outdir`
  with `-o`, `--keep` with a cleanup flag, or `--cleanup-converted` without
  `--delete-originals`.
- `LICENSE` (MIT), `CHANGELOG.md`, and a GitHub Actions CI workflow
  (`.github/workflows/ci.yml`).

**Changed**

- `--keep` is deprecated. It is still accepted as a no-op because originals are
  kept by default, prints a deprecation warning, and cannot be combined with
  `--delete-originals` or `--cleanup-converted`.
- `--workers 0` (the default) now resolves to at most 8 workers and never more
  than the CPU count (`min(8, CPU count)`), then is capped by the number of
  conversion jobs. An explicit `--workers N` is still honored as given. In the
  previous single-script version, `0` used the full CPU count.
- Progress: the live progress bar is only shown on interactive terminals
  (TTY). Non-TTY output gets plain status lines, no carriage returns and
  LF-only line endings. Only actual conversion jobs count toward the speed and
  ETA, and no bar is shown when there is nothing to convert.
- Failures and warnings go to stderr, including the failure summary
  (`Failed conversions (N):`). `-q/--quiet` suppresses the progress bar and
  per-file `OK`/`SKIP`/`DRY-RUN` lines, but keeps the final summary, failures,
  warnings and cleanup result.
- Output streams are reconfigured with `errors="replace"` so paths containing
  characters the console code page cannot encode no longer break output.
- Output-path validation: a folder output (folder input or `--outdir`) that
  exists as a file is rejected with exit code 2, as is a single-file
  `-o target.png` that exists as a directory. A per-file destination that is a
  directory is reported as a failed conversion with
  `destination is a directory: ...` (exit code 1) and is never removed, even
  with `--overwrite`. Validation now also runs when no `.webp` files are
  found, so a folder with no WebP files plus `-o <existing file>` still exits
  with code 2.
- Interrupt handling: Ctrl+C during cleanup or report writing now exits with
  code 130 and prints
  `Interrupted. Cleanup or report writing may be incomplete.`; no JSON report
  is written. Interrupting during conversion keeps
  `Interrupted. No original source files were removed.` and exit code 130.
- Launcher: position 4 is now a cleanup mode. Empty, `keep`, `1` and `true`
  keep originals (the default); `delete` and `delete-originals` pass
  `--delete-originals`; `cleanup` passes `--delete-originals
  --cleanup-converted`; an unknown value prints a warning and keeps originals.
  `NO_PAUSE=1` still skips the final pause, and the launcher falls back from
  `py` to `python` when the `py` launcher is unavailable.

**Docs and tests**

- `README.md` and `README.zh-TW.md` rewritten for 2.0.0, including the new
  default, cleanup flags, all CLI options, the JSON report schema, launcher
  cleanup modes and exact exit codes.
- Tests cover the cleanup modes, quiet and non-TTY output, executors, JSON
  reports, validation errors, animated WebP warnings, Unicode filenames and
  EXIF orientation. Launcher tests live in `tests/test_launcher.py` and run on
  Windows only.
- CI runs the unit test suite on Windows and Ubuntu with Python 3.8, 3.10 and
  3.12.

### 繁體中文

**破壞性變更**

- 原始檔現在**預設保留**。先前的單一指令碼版本會在整次執行零失敗後刪除轉換成功
  的 `.webp` 原始檔；清理現在必須明確啟用：
  - `--delete-originals` 只在整次執行零失敗時，刪除轉換成功的原始檔。
  - `--cleanup-converted`（必須搭配 `--delete-originals`）在其他檔案轉換失敗時，
    仍會刪除轉換成功的原始檔。被跳過或失敗的原始檔一律不會被刪除。輸入根資料夾
    永遠不會被刪除；因移除原始檔而變空的上一層資料夾會被移除。

**新增**

- 套件拆分：原本的單一指令碼改為 `webp2png` 套件（`cli`、`converter`、`cleanup`、
  `progress`、`report`、`__main__`、`__init__`）。`webp_to_png_batch.py` 成為薄
  進入點，`python -m webp2png` 也能執行相同的命令列介面。
- 新增命令列選項：`--executor {auto,threads,processes}`、`-q/--quiet`、
  `--report-json PATH` 與 `--version`（輸出 `webp_to_png_batch.py 2.0.0`）。
- 自適應執行器 `--executor auto`（預設）：解析出的 worker 數為 1（例如只有一個
  轉換工作或使用 `--workers 1`）時直接依序轉換；否則小型批次使用 `threads`，
  待轉換工作達 48 個以上或待轉換原始檔總大小達 15 MiB
  （15 * 1024 * 1024 位元組）以上時使用 `processes`；auto 搭配 threads 且待轉換
  工作少於 16 個時，worker 數上限為 4。也可明確指定 `--executor threads` 或
  `--executor processes`。
- 新增清理選項：`--delete-originals` 與 `--cleanup-converted`。
- JSON 執行報告：在轉換與清理完成後（包含試運行）以原子方式寫入，並自動建立
  上層資料夾。內容包含選項、計數、每個檔案的結果與清理細節。
- 動畫 WebP 只轉換第一幀時，在標準錯誤輸出警告，例如
  `WARNING: <source> is an animated WebP (N frames); only the first frame was converted.`
- 驗證無效的選項組合（結束代碼 2），例如同時使用 `--outdir` 與 `-o`、同時使用
  `--keep` 與清理選項，或未搭配 `--delete-originals` 就使用
  `--cleanup-converted`。
- `LICENSE`（MIT）、`CHANGELOG.md` 與 GitHub Actions CI 工作流程
  （`.github/workflows/ci.yml`）。

**變更**

- `--keep` 已棄用。由於原始檔預設保留，它仍會被接受但不會有作用，並印出棄用
  警告；不可與 `--delete-originals` 或 `--cleanup-converted` 同時使用。
- `--workers 0`（預設）現在最多解析為 8 個 workers，且不超過 CPU 核心數
  （`min(8, CPU 核心數)`），再以待轉換工作數為上限。明確指定 `--workers N` 仍會
  照指定使用。先前的單一指令碼版本中，`0` 會使用全部 CPU 核心。
- 進度顯示：即時進度條只在互動式終端機（TTY）顯示。非 TTY 輸出只會有純文字
  狀態列，不會出現歸位字元，換行也只使用 LF。只有實際的轉換工作會計入速度與
  ETA；沒有需要轉換的檔案時不會顯示進度條。
- 失敗與警告都輸出到標準錯誤，包含失敗摘要（`Failed conversions (N):`）。
  `-q/--quiet` 會隱藏進度條與每個檔案的 `OK`/`SKIP`/`DRY-RUN` 狀態列，但仍保留
  最終摘要、失敗訊息、警告與清理結果。
- 輸出串流會以 `errors="replace"` 重新設定，讓含有主控台字碼頁無法編碼字元的
  路徑不再造成輸出中斷。
- 輸出路徑驗證：若資料夾輸出（資料夾輸入或 `--outdir`）的目標路徑是既有的檔案，
  會以結束代碼 2 拒絕執行；單一檔案輸入的 `-o target.png` 若指向既有資料夾也一樣。
  個別檔案的目標若是既有資料夾，會回報為轉換失敗並顯示
  `destination is a directory: ...`（結束代碼 1），且絕不會移除該資料夾，即使
  使用 `--overwrite` 亦然。即使找不到 `.webp` 檔案，也會執行輸出路徑驗證，
  因此沒有 WebP 檔案的資料夾搭配 `-o <既有檔案>` 仍會以結束代碼 2 結束。
- 中斷處理：在清理或寫入報告期間按 Ctrl+C，現在會以結束代碼 130 結束並輸出
  `Interrupted. Cleanup or report writing may be incomplete.`（不會寫入 JSON
  報告）。轉換途中中斷仍會輸出
  `Interrupted. No original source files were removed.` 並以結束代碼 130 結束。
- 啟動器：第 4 個位置參數改為清理模式。空白、`keep`、`1`、`true` 代表保留原始檔
  （預設）；`delete` 與 `delete-originals` 會傳入 `--delete-originals`；`cleanup`
  會傳入 `--delete-originals --cleanup-converted`；無法辨識的值會印出警告並保留
  原始檔。`NO_PAUSE=1` 仍可略過最後的暫停；沒有 `py` 啟動器時會改用 `python`。

**文件與測試**

- 依 2.0.0 重寫 `README.md` 與 `README.zh-TW.md`，內容包含新的預設行為、清理選項、
  所有命令列選項、JSON 報告結構、啟動器清理模式與完整的結束代碼。
- 測試涵蓋清理模式、安靜與非 TTY 輸出、執行器、JSON 報告、驗證錯誤、動畫 WebP
  警告、Unicode 檔名與 EXIF 方向。啟動器測試位於 `tests/test_launcher.py`，只在
  Windows 上執行。
- CI 在 Windows 與 Ubuntu 上，以 Python 3.8、3.10 與 3.12 執行單元測試。

## History / 歷史

- The previous single-script version of this tool (`webp_to_png_batch.py`)
  predates this changelog and was never published as a tagged release; see the
  Git history for details. / 本工具先前的單一指令碼版本（`webp_to_png_batch.py`）
  早於本變更記錄，且從未以標籤版本發布；詳細內容請見 Git 記錄。
