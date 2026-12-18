# WebP 轉 PNG 批次轉換工具

[![CI](https://github.com/226914011/webp2png/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/226914011/webp2png/actions/workflows/ci.yml)

[English](README.md) | 繁體中文

版本 2.0.2

一個可批次把 `.webp` 圖片轉換成 `.png` 的 Python 小工具。支援單一檔案或整個
資料夾、可平行轉換、顯示進度，並附有可雙擊執行的 Windows 啟動器。

> **2.0.1 恢復預設清理：** 原始 `.webp` 檔會在整次執行完全成功後移除，與先前的
> 單一指令碼版本相同（2.0.0 曾短暫改為預設保留原始檔）。若要保留原始檔，請使用
> `--keep`；若要在其他檔案失敗時仍移除轉換成功的原始檔，請使用
> `--cleanup-converted`。詳見下方「從先前的單一指令碼版本升級」一節。

## 功能

- 支援單一檔案或資料夾輸入；資料夾輸入可加上 `-r` 遞迴搜尋子資料夾
- 以 `--workers N` 平行轉換（預設最多 8 個 workers，且不超過 CPU 核心數）；
  `--executor {auto,threads,processes}` 可選擇自動、執行緒集區或行程集區
- 在互動式終端機顯示即時進度條（`done/total`、百分比、速度（檔案/秒）與 ETA），
  並保留每個檔案的狀態訊息；可用 `-q/--quiet` 與 `--progress-interval S` 調整輸出
- 保留透明資訊（輸出 RGBA），不透明的圖片則保持 RGB，讓 PNG 檔案更小
- 依 EXIF 方向校正，並以原子方式寫入 PNG（先寫暫存檔再取代），儲存失敗時
  不會留下損毀的 PNG
- 預設跳過已存在的 PNG；加上 `--overwrite` 才會覆寫
- 可就地輸出、輸出到自訂資料夾，或自動輸出到同層的 `<名稱>_output` 資料夾
- 預設會安全清理：轉換成功的原始 `.webp` 檔會在整次執行完全成功（零轉換失敗）後
  移除，與原本的單一指令碼行為相同。被跳過或失敗的原始檔一律不會被刪除，輸入根
  資料夾永遠不會被移除。若要保留原始檔請使用 `--keep`；若要在其他檔案失敗時仍
  移除轉換成功的原始檔請使用 `--cleanup-converted`
- `--dry-run` 可預覽而不寫入或刪除任何檔案
- `--report-json PATH` 會寫出可供程式讀取的 JSON 執行報告
- 動畫 WebP 只轉換第一幀，並顯示警告
- 在舊版主控台字碼頁上也能安全輸出 Unicode；非 TTY 輸出為不含歸位字元的純文字
- 支援 UNC / 網路路徑、以固定順序處理檔案，並提供清楚的結束代碼
- 具備自動化測試與 Windows、Ubuntu 的 GitHub Actions CI

## 檔案說明

| 路徑 | 用途 |
| --- | --- |
| `webp_to_png_batch.py` | 薄型可執行進入點（保留舊的指令名稱）；委派給 `webp2png` 套件 |
| `webp2png/` | 實作套件：`__init__.py`（版本與 `main`）、`__main__.py`（`python -m webp2png`）、`cli.py`（參數解析、執行流程、摘要）、`converter.py`（檔案探索、輸出路徑、轉換、執行器選擇）、`cleanup.py`（原始檔清理）、`progress.py`（進度與狀態輸出）、`report.py`（JSON 報告） |
| `webp_to_png_launcher.bat` | Windows 啟動器（適合雙擊使用） |
| `requirements.txt` | Python 相依套件（`Pillow>=9.0.0`） |
| `tests/` | 單元測試（`test_webp_to_png.py`，以及僅限 Windows 的 `test_launcher.py`） |
| `.github/workflows/ci.yml` | GitHub Actions CI 工作流程 |
| `README.md` | 英文說明文件 |
| `README.zh-TW.md` | 繁體中文說明文件 |
| `CHANGELOG.md` | 版本變更記錄 |
| `LICENSE` | MIT 授權 |

啟動器預設使用與它同資料夾的 `img/` 作為輸入資料夾，若不存在會自動建立。

## 需求與安裝

- Python 3.7 或更新版本
- Pillow 9.0.0 或更新版本（請見 `requirements.txt`）

先安裝相依套件一次：

```bat
py -3 -m pip install -r requirements.txt
```

如果系統沒有 `py` 啟動器，請把 `py -3` 換成 `python`。

## 快速開始

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4
```

這會把 `D:\photos\webp` 下所有 `.webp`（包含子資料夾）轉成原始檔旁邊的 `.png`，
並在整次執行完全成功後**移除轉換成功的原始檔**。若要保留原始檔：

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4 --keep
```

只有在整次執行零轉換失敗時才會移除原始檔；被跳過或失敗的原始檔一律保留。

在儲存庫根目錄執行（或把儲存庫加入 `PYTHONPATH`）時，也可以用模組方式執行相同的
命令列介面：

```bat
py -3 -m webp2png "D:\photos\webp" -r --workers 4
```

`py -3 webp_to_png_batch.py --help` 會列出所有選項；`--version` 會輸出
`webp_to_png_batch.py 2.0.2`。

## 從先前的單一指令碼版本升級

- **恢復預設清理（2.0.1）。** 先前的單一指令碼版本會在整次執行完全成功後移除
  轉換成功的 `.webp` 原始檔。2.0.1 恢復該行為：只要整次執行零失敗，預設就會移除
  原始檔（2.0.0 曾短暫改為必須明確啟用清理，並預設保留原始檔）。只有轉換成功的
  原始檔會被移除；被跳過或失敗的原始檔一律不會被移除，輸入根資料夾永遠不會被
  刪除。
- `--keep` 會保留原始檔。它已不再棄用，也不會印出警告（2.0.0 曾將它視為已棄用的
  無作用選項）。它不可與 `--delete-originals` 或 `--cleanup-converted` 同時使用
  （結束代碼 2）。
- `--cleanup-converted` 現在可以單獨使用（不再需要 `--delete-originals`），即使
  其他檔案失敗，仍會移除每個轉換成功的原始檔。它不可與 `--keep` 同時使用。
- `--delete-originals` 現在是因為預設就會刪除而保留的已棄用無作用別名；它會在標準
  錯誤輸出
  `WARNING: --delete-originals is deprecated; originals are removed by default.`
  警告。它不可與 `--keep` 同時使用，但可與 `--cleanup-converted` 一起使用。
- 新增選項：`--executor`、`-q/--quiet`、`--report-json PATH` 與 `--version`。
- `--workers 0`（預設）現在最多解析為 8 個 workers，且不超過 CPU 核心數；先前的
  單一指令碼版本會使用全部 CPU 核心。明確指定 `--workers N` 仍然照用。兩者都會再
  以轉換工作數為上限。
- 進度輸出改變：即時進度條只在 TTY 顯示；重新導向或管線輸出只會有純文字狀態列，
  不會有歸位字元。失敗與警告輸出到標準錯誤，包含 `Failed conversions (N):` 摘要。
- 啟動器：第 4 個位置參數現在是清理模式。空白、`delete` 與 `delete-originals`
  使用預設行為（整次執行完全成功後刪除轉換後的原始檔）；`keep`、`1`、`true` 會
  傳入 `--keep`；`cleanup` 會傳入 `--cleanup-converted`；無法辨識的值會印出警告
  並保留原始檔。
- 實作已移到 `webp2png` 套件。`webp_to_png_batch.py` 現在是薄型進入點，命令列
  介面相同。
- 2.0.2：Windows 啟動器支援 `WEBP2PNG_PYTHON` 環境變數（指向 `python.exe` 的
  完整路徑），優先於 `py -3`／`python` 的預設選擇；CI 的 Python 3.8 工作改用
  `ubuntu-22.04`，並更新 `actions/checkout` 與 `actions/setup-python` 版本。

## 啟動器用法（Windows）

```bat
webp_to_png_launcher.bat [輸入] [輸出|outdir] [workers] [清理模式] [進度更新間隔] [其他參數...]
```

啟動器一律會遞迴轉換，並把下列參數傳給 `webp_to_png_batch.py`。

| 位置 | 意義 |
| --- | --- |
| 1 | 輸入資料夾。預設為啟動器旁的 `img`，若不存在會自動建立。 |
| 2 | 輸出資料夾、`outdir`（表示 `<輸入>_output`），或留空／省略表示就地輸出。 |
| 3 | workers 數量。`0`（預設）最多使用 8 個 workers，且不超過 CPU 核心數；明確指定則照用，並以轉換工作數為上限。 |
| 4 | 清理模式：空白 / `delete` / `delete-originals` 表示在整次執行完全成功後刪除轉換後的原始檔（預設；不傳任何清理旗標）；`keep` / `1` / `true` 表示保留原始檔（`--keep`）；`cleanup` 表示即使其他檔案失敗也刪除轉換後的原始檔（`--cleanup-converted`）；無法辨識的值會印出警告並保留原始檔。 |
| 5 | 進度條重繪間隔（秒），例如 `0.5`。 |
| 6+ | 直接傳給 `webp_to_png_batch.py` 的額外參數，例如 `--overwrite --optimize --report-json "D:\reports\run.json"`。 |

若不需要某個位置參數，可以用一對空引號（`""`）略過。例如在不設定輸出資料夾的
情況下保留原始檔：
`webp_to_png_launcher.bat "D:\photos\webp" "" 4 keep`。

設定環境變數 `NO_PAUSE=1` 可略過最後的暫停。設定 `WEBP2PNG_PYTHON` 為某個
Python 直譯器的完整路徑（例如虛擬環境的 `python.exe`），可讓啟動器改用該
直譯器，而不使用 PATH 上的 `py -3`／`python`。把
`webp_to_png_launcher.bat --help`（或 `-h` / `/?`）放在第一個參數，會印出簡短的
用法說明。

### 範例

轉換預設的 `img` 資料夾（可直接雙擊，或不加參數執行）。PNG 會寫在原始檔旁邊，
轉換成功的原始檔會在整次執行完全成功後移除（預設行為）：

```bat
webp_to_png_launcher.bat
```

遞迴就地轉換整個資料夾（整次執行完全成功後會移除原始檔）：

```bat
webp_to_png_launcher.bat "D:\photos\webp"
```

把 UNC 資料夾轉換到自訂輸出資料夾，並使用 4 個 workers。除非傳入 `keep`，否則
輸入資料夾中轉換成功的原始檔會在整次執行完全成功後移除：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4
```

輸出到同層自動命名的 `MasterFolder_output` 資料夾：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir
```

保留原始檔：

```bat
webp_to_png_launcher.bat "D:\photos\webp" "" 4 keep
```

即使部分檔案失敗，也刪除所有轉換後的原始檔（傳入 `--cleanup-converted`）：

```bat
webp_to_png_launcher.bat "D:\photos\webp" "" 4 cleanup
```

保留原始檔、設定進度更新間隔並傳入額外旗標：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir 4 keep 0.5 --overwrite --optimize
```

預覽執行，不變更任何檔案：

```bat
webp_to_png_launcher.bat "D:\photos\webp" outdir 4 keep 0.5 --dry-run
```

## 直接使用 Python

```bat
py -3 webp_to_png_batch.py [選項] 輸入
py -3 -m webp2png [選項] 輸入
```

「輸入」是單一 `.webp` 檔案或包含 `.webp` 檔案的資料夾。

| 選項 | 說明 |
| --- | --- |
| `-o PATH`, `--output PATH` | 輸出檔案或資料夾。單一檔案輸入時可以是目標 `.png` 檔或資料夾；資料夾輸入時必須是資料夾。不可與 `--outdir` 同時使用。 |
| `-r`, `--recursive` | 輸入為資料夾時，一併搜尋子資料夾。 |
| `--overwrite` | 覆寫已存在的 PNG。 |
| `--dry-run` | 只顯示會轉換哪些檔案，不寫入 PNG，也不刪除原始檔。 |
| `--optimize` | 啟用 PNG 最佳化（檔案較小、速度較慢）。 |
| `--compress-level 0-9` | PNG 壓縮等級（0 最快，9 最小）。預設為 `6`。 |
| `--workers N` | 同時轉換的檔案數。`0`（預設）最多解析為 8 個 workers，且不超過 CPU 核心數；明確指定則照用。實際數量會以轉換工作數為上限。必須為 0 或更大。 |
| `--outdir` | 輸出到同層的 `<輸入資料夾>_output` 資料夾（單一檔案則為 `<主檔名>_output`）。不可與 `-o` 同時使用。 |
| `--keep` | 保留原始 `.webp` 檔而不刪除。不可與 `--delete-originals` 或 `--cleanup-converted` 同時使用。 |
| `--progress-interval S` | 兩次進度重繪之間的最短秒數。預設為 `0.1`。必須為 0 或更大。 |
| `--delete-originals` | **已棄用**的無作用別名：原始檔預設就會被移除。會在標準錯誤輸出棄用警告。不可與 `--keep` 同時使用；可與 `--cleanup-converted` 一起使用。 |
| `--cleanup-converted` | 即使其他檔案失敗，仍移除每個轉換成功的原始檔。可單獨使用（不需要 `--delete-originals`）。不可與 `--keep` 同時使用。 |
| `--executor {auto,threads,processes}` | 轉換執行器。預設為 `auto`：只有一個有效 worker 時直接依序轉換，否則依批次大小選擇執行緒或行程。詳見下方「執行器」一節。 |
| `-q`, `--quiet` | 隱藏即時進度條與每個檔案的 `OK`/`SKIP`/`DRY-RUN` 狀態列。最終摘要、失敗摘要、警告與清理結果仍會輸出。 |
| `--report-json PATH` | 把本次執行的 JSON 報告寫到 `PATH`；會自動建立上層資料夾。 |
| `--version` | 輸出 `webp_to_png_batch.py 2.0.2` 後結束。 |
| `-h`, `--help` | 顯示說明後結束。 |

無效的選項組合與參數解析錯誤會以結束代碼 2 結束：`--outdir` 與 `-o` 同時使用、
`--keep` 與 `--delete-originals` 或 `--cleanup-converted` 同時使用、
`--workers` 或 `--progress-interval` 為負數、`--compress-level` 超出 0-9，或無法
辨識的 `--executor` 值。

### 執行器

選擇執行器之前，會先決定 worker 數量：

- `--workers N`（`N > 0`）會照指定使用。
- `--workers 0`（預設）會解析為 `min(8, CPU 核心數)` 個 workers，也就是最多
  8 個，且不超過 CPU 核心數。
- 無論哪一種，worker 數量都會再以待轉換的工作數為上限。

接著由 `--executor` 決定這些 workers 的執行方式：

- `--executor auto`（預設）：
  - 若解析出的 worker 數為 1（例如只有一個轉換工作，或使用 `--workers 1`），
    則不啟動集區，直接依序逐一轉換。
  - 否則，當待轉換工作有 48 個以上，**或**待轉換的原始檔總大小達到 15 MiB
    （15 × 1024 × 1024 位元組）以上時，使用 `processes`；其他情況使用
    `threads`。
  - 當 `auto` 選擇 `threads` 且待轉換工作少於 16 個時，worker 數會再上限為 4。
- `--executor threads` 一律使用執行緒集區（沒有 4 個 worker 的上限）。
- `--executor processes` 一律使用行程集區。

這些門檻來自下方「效能建議」一節的基準測試：小型批次以執行緒集區最快，大型批次
則在行程集區的啟動成本攤提後勝出。

### 範例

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

## 行為細節

### 輸出路徑規則

- **就地輸出**（沒有 `-o` 也沒有 `--outdir`）：在原始 `.webp` 旁邊寫入
  `<原始檔名>.png`。
- **資料夾輸入**搭配 `-o OUT` 或 `--outdir`：在輸出根資料夾下保留輸入的目錄結構。
- **單一檔案輸入**搭配 `-o FILE.png`：直接寫入該檔案。若 `-o` 指向資料夾（任何不
  以 `.png` 結尾的值），會在該資料夾內以 `<主檔名>.png` 輸出。
- `--outdir` 會在輸入資料夾旁邊推導出 `<輸入資料夾>_output`（單一檔案輸入則是在
  旁邊推導出 `<主檔名>_output`）。
- 輸出資料夾會在寫入 PNG 時視需要自動建立。
- 若資料夾輸出（資料夾輸入或 `--outdir`，不論輸入種類）的目標路徑已是既有的檔案，
  會回報錯誤並以結束代碼 2 結束。單一檔案輸入的 `-o` 值以 `.png` 結尾且指向既有
  資料夾時，也同樣是結束代碼 2 的錯誤。
- 即使找不到 `.webp` 檔案，也會執行輸出路徑驗證：沒有 WebP 檔案的資料夾搭配
  `-o <既有檔案>` 仍會以結束代碼 2 結束，而不是顯示 `No .webp files found.` 並
  以 0 結束。
- 若個別檔案的目標是既有的資料夾，該檔案會以
  `destination is a directory: <目標>` 失敗，整次執行以結束代碼 1 結束。即使使用
  `--overwrite`，該資料夾也絕不會被移除或取代。

### 跳過與覆寫

預設會跳過已存在的 PNG，且對應的 `.webp` 原始檔永遠不會被刪除。使用 `--overwrite`
時會取代 PNG，並讓轉換後的原始檔符合一般清理條件（除非使用 `--keep` 或
`--dry-run`，否則會在整次執行完全成功後被移除）。

### 清理安全規則

轉換成功的原始 `.webp` 檔預設會在所有轉換完成後被移除，但僅限整次執行零失敗時
（與先前的單一指令碼版本相同）。若要保留原始檔，請使用 `--keep`；若要即使其他
檔案失敗仍移除轉換成功的原始檔，請加上 `--cleanup-converted`。只有轉換成功的
原始檔才可能被移除。

| 選項 | 報告中的 `cleanup.mode` | 會刪除的內容 |
| --- | --- | --- |
| 無（預設），或 `--delete-originals`（已棄用的無作用別名） | `on-success` | 轉換成功的原始檔，且僅限整次執行零失敗時 |
| `--cleanup-converted`（可搭配或不搭配 `--delete-originals`） | `converted-only` | 轉換成功的原始檔，即使其他檔案失敗 |
| `--keep` | `none` | 不刪除任何東西 |
| 以上任一項加上 `--dry-run` | `none` | 不刪除任何東西（也不會寫入 PNG） |

- 被跳過或轉換失敗的原始檔永遠不會被刪除。
- 使用預設策略時，只要有一個轉換失敗，整次執行就不會移除任何原始檔。使用
  `--cleanup-converted` 時，即使其他檔案失敗，仍會移除轉換成功的原始檔。
- 移除原始檔後，輸入資料夾內因移除而變空的上一層資料夾也會被移除。輸入根資料夾
  本身永遠不會被移除。這也適用於單一檔案輸入：原始檔可以被移除，但其所在資料夾
  不會被移除。
- `--dry-run` 不會刪除任何東西。
- 若移除原始檔失敗，會把
  `ERROR: Failed to remove source file: <路徑> (<錯誤>)` 印到標準錯誤，仍會回報
  清理結果，並以結束代碼 1 結束。
- 清理訊息：試運行會輸出 `Dry run: original source removal skipped.`；`--keep`
  會輸出 `Original sources kept because --keep was provided.`；預設策略因失敗而
  略過移除時會輸出 `Original sources not removed because conversion had failures.`。
  實際執行清理時會輸出
  `Source cleanup result: removed_webp=..., removed_empty_dirs=..., failed=...`
  （若沒有可移除的轉換成功原始檔，則輸出
  `No converted source files to remove.`）。資料夾輸入另外會輸出
  `Kept input root folder: <輸入>`。

### 試運行

`--dry-run` 會以 `DRY-RUN: <原始檔> -> <目標>` 回報每個原始檔，不寫入 PNG，也不
刪除任何東西。最終輸出為 `Done. converted=0, skipped=..., failed=...`，接著是
`Dry run: N file(s) would be converted.`。也會輸出
`Dry run: original source removal skipped.`。試運行的 JSON 報告中，清理模式為
`none`。

### 進度與輸出串流

- 在互動式終端機（TTY）上，即時進度條會顯示 `done/total`、百分比、速度（`f/s`）
  與 ETA。`--progress-interval S` 設定兩次重繪之間的最短時間（預設 0.1 秒；畫面
  閃爍時可調高）。
- 只有實際的轉換工作會計入進度條、速度與 ETA。被跳過的檔案或試運行中會轉換的
  檔案，會在進度條開始前以狀態列個別回報。沒有轉換工作時不會顯示進度條。
- 每個檔案的狀態列：標準輸出為 `OK: <原始檔> -> <目標>`、
  `SKIP (exists): <目標>`、`DRY-RUN: <原始檔> -> <目標>`；失敗則在標準錯誤輸出
  `FAIL: <原始檔> (<錯誤>)`。
- 標準輸出不是 TTY（管線、重新導向、CI 記錄）時，不會寫入進度條或歸位字元，只會
  有以 LF 換行的純文字狀態列。最終摘要仍會輸出。
- 失敗與警告都輸出到標準錯誤。轉換結束後，失敗摘要 `Failed conversions (N):`
  會印到標準錯誤，接著每個失敗各一行 `<原始檔>: <錯誤>`。
- `-q/--quiet` 會隱藏進度條與每個檔案的 `OK`/`SKIP`/`DRY-RUN` 狀態列，但保留最終
  摘要、`FAIL:` 狀態列、警告、失敗摘要與清理結果。
- 標準輸出的最終摘要：`Done. converted=..., skipped=..., failed=...`。試運行時接著
  輸出 `Dry run: N file(s) would be converted.`。
- 輸出串流會以 `errors="replace"` 重新設定，讓主控台字碼頁無法編碼的檔名不會在
  舊系統上中斷輸出；實際的檔案操作仍使用真正的 Unicode 路徑。

### 圖片處理與警告

- 保留透明資訊：含透明度的圖片會存成 RGBA；不透明的圖片存成 RGB，這比強制存成
  RGBA 讓 PNG 更小。
- 儲存前會先對像素套用 EXIF 方向。
- 每個 PNG 都以原子方式寫入：先把圖片存到目標資料夾中的暫存檔，再移到目標位置，
  因此儲存失敗時不會在目標路徑留下損毀的 PNG。
- 動畫 WebP 只會轉換第一幀，並在標準錯誤輸出警告：
  `WARNING: <原始檔> is an animated WebP (N frames); only the first frame was converted.`
- 無法轉換的檔案不會中斷整批：它會列在 `Failed conversions (N):` 下、計為失敗，
  整次執行以結束代碼 1 結束。

### JSON 報告（`--report-json PATH`）

報告會在轉換與清理完成後以原子方式寫入（UTF-8 JSON；先寫暫存檔再取代）。不存在
的上層資料夾會自動建立。

只要找到至少一個 `.webp` 原始檔，報告便會在正常完成時寫入，包括：

- 執行成功，以及有轉換失敗或移除原始檔失敗的執行（結束代碼 1）；
- 試運行；
- 所有檔案都被跳過的執行；
- 所有檔案都失敗的執行。

下列情況**不會**寫入報告：

- 輸入路徑不存在（結束代碼 2）；
- 找不到 `.webp` 檔案（結束代碼 0）；
- 命令列參數無效，或選項組合被拒絕（結束代碼 2）；
- 輸出路徑在驗證時被拒絕（結束代碼 2）；
- 缺少 Pillow（結束代碼 1）；
- 使用 `--help` 或 `--version`（結束代碼 0）；
- 以 Ctrl+C 中斷（結束代碼 130）。

若寫入報告失敗，會把 `ERROR: Failed to write JSON report to <路徑>: <錯誤>` 印到
標準錯誤，並以結束代碼 1 結束。此時轉換與清理都已經完成。

頂層欄位：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `version` | string | 本版本的 `"2.0.2"`。 |
| `started_at`, `finished_at` | string | 含 UTC 時差的 ISO 8601 當地時間，例如 `2026-12-16T10:00:00.123456+08:00`。 |
| `input` | string | 命令列上指定的輸入路徑。 |
| `output` | string 或 `null` | 實際生效的輸出路徑（包含 `--outdir` 推導出的路徑）；就地輸出時為 `null`。 |
| `options` | object | `recursive`、`overwrite`、`dry_run`、`optimize`、`compress_level`、`workers`、`executor`，都是命令列上的原始值：`workers: 0` 表示預設解析方式（最多 8 個 workers，且不超過 CPU 核心數），要求自動模式時 `executor` 保持 `"auto"`。 |
| `counts` | object | `total`、`converted`、`skipped`、`failed`、`would_convert`。`total = converted + skipped + failed + would_convert`；`would_convert` 是 `dry_run` 陣列的項目數，非試運行時為 `0`。 |
| `converted` | array | 轉換成功檔案的 `{"source", "target"}` 項目。 |
| `skipped` | array | PNG 已存在而跳過之檔案的 `{"source", "target"}` 項目。 |
| `dry_run` | array | 試運行時會轉換之檔案的 `{"source", "target"}` 項目。 |
| `failed` | array | 轉換失敗的 `{"source", "target", "error"}` 項目。 |
| `cleanup` | object | `mode`、`removed_sources`、`removed_empty_dirs`、`failed`。 |

`cleanup` 的細節：

- `mode` 是清理**策略**，不代表實際是否刪除了檔案：預設為 `"on-success"`（即使
  執行有失敗而未刪除任何檔案，或提供了無作用的 `--delete-originals`，也一樣）；
  使用 `--cleanup-converted` 時為 `"converted-only"`（可搭配或不搭配
  `--delete-originals`）；使用 `--keep` 或任何 `--dry-run` 時為 `"none"`。
- `removed_sources` 只列出實際被移除的原始檔。
- `removed_empty_dirs` 是被移除的空資料夾數量。
- `failed` 列出無法移除之原始檔的 `{"path", "error"}` 項目。

陣列皆經過排序：`converted`、`skipped`、`dry_run` 與 `failed` 依 `source` 排序；
`cleanup.removed_sources` 與 `cleanup.failed` 依路徑排序。路徑使用作業系統原生的
分隔符號（Windows 為 `\`）。

報告範例（預設清理，一個檔案轉換成功，另一個 PNG 因已存在而被跳過）：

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

### 中斷執行

按下 Ctrl+C 會以結束代碼 130 結束。訊息依中斷時機而異：

- 轉換途中：輸出 `Interrupted. No original source files were removed.`。不會執行
  清理，也不會寫入 JSON 報告；已經完成的 PNG 會保留。佇列中的轉換會被取消，但
  已在轉換檔案的行程集區 worker 不會被強制終止，可能仍會完成該檔案。
- 清理或寫入報告途中（轉換已完成後）：輸出
  `Interrupted. Cleanup or report writing may be incomplete.`。部分原始檔可能
  已被移除，且不會寫入 JSON 報告。

### 結束代碼

| 代碼 | 意義 |
| --- | --- |
| `0` | 成功：所有轉換都成功（包含所有檔案都被跳過，或輸出 `No .webp files found.`），沒有原始檔移除失敗，且已寫入報告（若有要求）。 |
| `1` | 至少一個轉換失敗、至少一個原始檔移除失敗、缺少 Pillow，或無法寫入 JSON 報告。 |
| `2` | 找不到輸入、參數或選項組合無效，或輸出路徑無效（即使找不到 `.webp` 檔案，也會驗證輸出路徑）。 |
| `130` | 使用者中斷（Ctrl+C），可能發生在轉換、清理或寫入報告期間。 |

## 效能建議

- `--workers 0`（預設）會把自動並行 workers 上限設為 8，即使機器有更多核心也
  一樣；需要更高並行度時請明確指定更大的 `--workers N`。
- `auto` 執行器的門檻來自基準測試。在 6 核心 / 12 執行緒的 Windows 機器上
  （Python 3.7.8、Pillow 9.5），小型批次以執行緒最快；100 張混合圖片時行程快
  約 23%；行程集區的啟動成本約 0.3–0.7 秒，使小型批次使用行程較慢。因此 `auto`
  在小型批次使用執行緒，並在待轉換工作達 48 個以上或原始檔總大小達 15 MiB 以上
  時改用行程。
- 網路磁碟較慢時，2 到 4 個 workers 通常比開很多 workers 更有效率。
- `--optimize` 會讓 PNG 更小，但處理時間較長，尤其在 workers 很多時更明顯。
- 不透明的圖片會以 RGB 而非 RGBA 儲存，可減少檔案大小。

## 限制

- 動畫 WebP 只會轉換第一幀。
- 把 WebP 轉成 PNG 通常會讓檔案變大，因為 PNG 是無損格式。

## 測試

```bat
py -3 -m unittest discover -s tests -v
```

測試會在暫存資料夾中執行，並需要先安裝 Pillow。
`tests/test_webp_to_png.py` 涵蓋轉換器、命令列介面、進度顯示、清理、JSON 報告與
驗證；`tests/test_launcher.py` 涵蓋 Windows 啟動器，在非 Windows 系統上會被略過。
GitHub Actions 會在 Windows 上以 Python 3.8、3.10 與 3.12，以及在 Ubuntu 上以
Python 3.10 與 3.12（另加 `ubuntu-22.04` 的 Python 3.8）執行相同的測試命令；
請見 [`.github/workflows/ci.yml`](.github/workflows/ci.yml)。

## 授權

MIT。請見 [LICENSE](LICENSE)。Copyright (c) 2026 226914011。

## 變更記錄

發布歷史請見 [CHANGELOG.md](CHANGELOG.md)。
