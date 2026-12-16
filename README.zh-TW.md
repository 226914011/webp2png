# WebP 轉 PNG 批次轉換工具

[English](README.md) | 繁體中文

一個可批次把 `.webp` 圖片轉換成 `.png` 的 Python 小工具。支援單一檔案或整個
資料夾，並附有可雙擊執行的 Windows 啟動器。

## 功能

- 支援單一檔案或資料夾輸入，加上 `-r` 可遞迴處理子資料夾
- 以 `--workers` 平行轉換
- 整體進度條會顯示 `done/total`、百分比、速度（檔案/秒）與 ETA，並保留每個
  檔案的狀態訊息
- 保留透明資訊（輸出 RGBA），不透明的圖片則保持 RGB，讓 PNG 檔案更小
- 依 EXIF 方向校正，並以原子方式寫入 PNG（先寫暫存檔再取代），儲存失敗時
  不會留下損毀的 PNG
- 預設跳過已存在的 PNG；加上 `--overwrite` 才會覆寫
- 可就地輸出、輸出到自訂資料夾，或自動輸出到 `<名稱>_output` 資料夾
- 安全的清理機制：只會刪除轉換成功的 WebP 原始檔，而且必須整次執行都沒有
  失敗。被跳過或轉換失敗的原始檔一律保留，輸入根資料夾永遠不會被刪除
- 支援 `--dry-run` 預覽
- 支援 UNC 或網路路徑，例如 `\\SERVER\Share\Photos\MasterFolder`
- 檔案處理順序固定，結束代碼清楚

## 檔案說明

| 檔案 | 用途 |
| --- | --- |
| `webp_to_png_batch.py` | Python 主程式 |
| `webp_to_png_launcher.bat` | Windows 啟動器（適合雙擊使用） |
| `requirements.txt` | Python 相依套件（Pillow） |
| `README.md` | 英文說明文件 |
| `README.zh-TW.md` | 繁體中文說明文件 |
| `tests/` | 自動化測試 |

啟動器預設使用與它同資料夾的 `img/` 作為輸入資料夾，若不存在會自動建立。

## 安裝

需要 Python 3.7 或更新版本。先安裝相依套件一次：

```bat
py -3 -m pip install -r requirements.txt
```

如果系統沒有 `py` 啟動器，請把 `py -3` 換成 `python`。

## 啟動器用法

```bat
webp_to_png_launcher.bat [輸入] [輸出或outdir] [workers] [keep] [進度更新間隔] [其他參數...]
```

| 位置 | 意義 |
| --- | --- |
| 1 | 輸入資料夾。預設為啟動器旁的 `img`。 |
| 2 | 輸出資料夾、`outdir`（表示 `<輸入>_output`），或留空表示就地輸出。 |
| 3 | 平行 workers 數量（`0` 表示使用 CPU 核心數）。 |
| 4 | `keep`、`1` 或 `true` 表示保留原始檔。 |
| 5 | 進度條重繪間隔（秒），例如 `0.5`。 |
| 6+ | 直接傳給 Python 主程式的額外參數，例如 `--overwrite --optimize`。 |

設定環境變數 `NO_PAUSE=1` 可略過最後的暫停。

### 範例

轉換預設 `img` 資料夾內的 `.webp`（可直接雙擊，或不加參數執行）。PNG 會輸出
在原始檔旁邊，轉換成功的 WebP 原始檔會被刪除：

```bat
webp_to_png_launcher.bat
```

遞迴轉換整個資料夾，就地在原位置輸出：

```bat
webp_to_png_launcher.bat "D:\photos\webp"
```

把 UNC 資料夾轉換到自訂輸出資料夾，並使用 4 個 workers：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" "D:\example\converted_output" 4
```

輸出到同層自動命名的 `MasterFolder_output` 資料夾：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir
```

保留原始檔並傳入額外參數：

```bat
webp_to_png_launcher.bat "\\SERVER\Share\Photos\MasterFolder" outdir 4 keep 0.5 --overwrite --optimize
```

## 直接使用 Python

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4
```

常用選項：

| 選項 | 說明 |
| --- | --- |
| `-o`, `--output PATH` | 輸出檔案或資料夾。 |
| `-r`, `--recursive` | 輸入為資料夾時遞迴檢查子資料夾。 |
| `--workers N` | 平行處理的 workers 數量。`0`（預設）使用 CPU 核心數。 |
| `--outdir` | 輸出到同層的 `<輸入>_output` 資料夾；不可與 `-o` 同時使用。 |
| `--overwrite` | 覆寫已存在的 PNG。 |
| `--dry-run` | 只預覽轉換，不寫入也不刪除任何檔案。 |
| `--optimize` | 啟用 PNG 最佳化（檔案較小但較慢）。 |
| `--compress-level 0-9` | PNG 壓縮等級。預設為 `6`。 |
| `--keep` | 成功後保留原始檔。 |
| `--progress-interval S` | 兩次進度條重繪之間的最短秒數。預設為 `0.1`。 |

範例：

```bat
py -3 webp_to_png_batch.py "D:\photos\webp" -r --outdir --workers 4
py -3 webp_to_png_batch.py "D:\photos\webp" -r --workers 4 --keep --progress-interval 0.5
py -3 webp_to_png_batch.py "D:\photos\webp\one.webp" --optimize
py -3 webp_to_png_batch.py "D:\photos\webp" -r -o "D:\photos\png" --dry-run
```

## 行為細節

### 輸出路徑規則

- 就地輸出（未指定輸出路徑）：在原始 WebP 旁邊產生 `<原始檔名>.png`。
- 資料夾輸入搭配 `-o OUT` 或 `--outdir`：在輸出根資料夾下保留原本的目錄結構。
- 單一檔案輸入搭配 `-o FILE.png`：直接寫入該檔案。若 `-o` 是資料夾（或是不以
  `.png` 結尾的路徑），會在該資料夾內以 `<主檔名>.png` 輸出。
- `--outdir` 會在輸入旁邊推導出 `<輸入資料夾>_output`（單一檔案則為
  `<主檔名>_output`）。

### 跳過與覆寫

預設會跳過已存在的 PNG，並保留對應的 `.webp` 原始檔。使用 `--overwrite` 時
會取代 PNG，轉換後的原始檔便符合清理條件。

### 清理安全規則

預設只有在轉換完全沒有失敗時才會刪除原始檔：

- 只刪除真正轉換成功的 WebP 原始檔。
- 因為 PNG 已存在而被跳過的原始檔會被保留。
- 只要有任一檔案轉換失敗，所有原始檔都不會被刪除，結束代碼為 `1`。
- 因本次清理而變空的子資料夾會被移除，但輸入根資料夾永遠不會被移除。
- `--keep` 會停用清理，`--dry-run` 不會寫入或刪除任何東西。

### 進度顯示

每處理完一個檔案後就會更新進度條，內容包含 `done/total`、百分比、速度與 ETA。
如果終端機畫面閃爍，可調高 `--progress-interval`（例如 `0.5` 或 `1.0`）。

### 結束代碼

| 代碼 | 意義 |
| --- | --- |
| `0` | 成功 |
| `1` | 至少有一個轉換或清理失敗 |
| `2` | 找不到輸入或參數無效 |
| `130` | 使用者中斷 |

## 效能建議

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
