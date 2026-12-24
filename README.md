# BFS 與 DFS 期末報告｜`.txt` 串接與作圖工具包

本工具包對應期末報告第 7、8 項需求：
- **7. 輸出結果**：BFS 與 DFS 找到的路徑並排，附 **路徑長度** 和 **走訪格數**
- **8. 比較**：走訪順序、是否保證最短路徑、時間與空間複雜度、適用情境

---

## 一、透過 `.txt` 串接三位隊友的標準流程

```text
[隊友 A：Python 地圖程式]
        │  輸出 map.txt
        ▼
[隊友 B：C 語言 BFS / DFS 程式]
        │  讀取 map.txt，輸出 result.txt（或分開輸出 bfs_result.txt、dfs_result.txt）
        ▼
[你負責的作圖工具：run_all.ps1 / plot_results.py / visualizer.html]
        │  產出高解析並排圖、走訪順序熱力圖、數據比較圖、比較總表
```

---

## 二、可直接複製貼給隊友的 `.txt` 介面規格

### 給「Python 地圖」隊友：`map.txt` 格式
請將產生的迷宮存成純文字檔 `map.txt`（C 語言最容易用 `fscanf` 讀取）：

```text
15 15
1 1 1 1 1 1 1 1 1 1 1 1 1 1 1
1 S 0 0 0 0 0 1 0 0 0 0 0 0 1
...
1 0 0 0 0 0 0 0 0 0 0 0 0 E 1
1 1 1 1 1 1 1 1 1 1 1 1 1 1 1
```

- 第 1 行：`列數 欄數`（`ROWS COLS`）
- 格點符號：`1`（或 `#`）= 牆壁、`0`（或 `.`）= 通路、`S`（或 `2`）= 起點、`E`（或 `3`）= 終點
- > 我們的作圖程式也有彈性解析，即使沒寫第一行 `ROWS COLS`、改成逗號分隔，或沒加空格（`#..S..E`）都能自動辨識！

### 給「C 語言 BFS / DFS」隊友：`result.txt` 格式
請 C 程式讀取 `map.txt` 後，把搜尋結果用 `printf` 印出（重導向存成 `result.txt` 即可）：

```text
BFS_VISITED: (1,1) (1,2) (2,1) ...
BFS_PATH: (1,1) (1,2) ... (13,13)
BFS_VISITED_COUNT: 110
BFS_PATH_LENGTH: 26
DFS_VISITED: (1,1) (2,1) (3,1) ...
DFS_PATH: (1,1) (2,1) ... (13,13)
DFS_VISITED_COUNT: 75
DFS_PATH_LENGTH: 48
```

- 座標格式為 `(列,欄)`，從 `(0,0)` 開始計算（也相容 `r,c` 或 `r c`）。
- 若隊友把 BFS 與 DFS 寫成兩個檔案，也可分別存成 `bfs_result.txt` 與 `dfs_result.txt`，裡面只要寫 `VISITED:` 和 `PATH:` 即可。
- `VISITED_COUNT` 與 `PATH_LENGTH` 若隊友忘記印出，作圖程式也會自動根據座標計算。

---

## 三、拿到隊友檔案後，怎麼一秒跑出結果？

### 方法 A：一鍵指令（自動用 CodeBlocks 的 gcc 編譯 + 跑結果 + 更新網頁與圖片）
在 PowerShell 切到本資料夾後執行：

```powershell
# 1. 同時有隊友的 map.txt 與 bfs_dfs.c（會自動編譯並執行 C 程式）
.\run_all.ps1 -MapFile .\map.txt -CSource .\bfs_dfs.c

# 2. 若隊友直接給你跑好的 map.txt 與 result.txt
.\run_all.ps1 -MapFile .\map.txt -ResultFile .\result.txt -SkipCompile

# 3. 若隊友分開給你 bfs_result.txt 與 dfs_result.txt
.\run_all.ps1 -MapFile .\map.txt -BfsFile .\bfs_result.txt -DfsFile .\dfs_result.txt -SkipCompile
```

### 方法 B：GitHub Pages 瀏覽器端 Python 視覺化（Pyodide WebAssembly，執行 `web_visualizer.py`）
1. 開啟 GitHub Pages（`https://markliao9453-pixelneon.github.io/BFSDFSbyMark/`），或在本機專案目錄執行 `python -m http.server 8000` 後開啟 `http://localhost:8000`。
2. 瀏覽器會透過 **Pyodide (CPython WebAssembly)** 直接載入並執行 [`web_visualizer.py`](web_visualizer.py)，自動載入內建範例並檢核 **Level 2 迷宮條件**（分岔點 ≥ 2、簡單環 ≥ 1、S→E 至少 2 種走法）。
3. 點上方按鈕載入 C 語言產出的 `map.txt` 與 `result.txt`（或分檔 `BFS.txt`、`DFS.txt`），支援即時切換「**並排路徑圖 / 路線差異疊圖 / 走訪順序熱力圖**」、播放「同步走訪動畫」，並一鍵匯出高解析 PNG 貼進簡報！

### 方法 C：使用 Python Matplotlib 批次產出 300 DPI 簡報圖（含選配動畫 GIF）
若已安裝 Python，先裝套件：
```powershell
pip install -r requirements.txt
```
再執行：
```powershell
python plot_results.py --map demo/sample_map.txt --result demo/sample_result.txt --gif
```
會自動在 `output/` 產生：
- `01_paths_side_by_side.png`（第 7 點主圖：路徑並排 + 路徑長度 + 走訪格數）
- `02_traversal_heatmap.png`（第 8 點：走訪順序熱力圖）
- `03_metrics_comparison.png`（數據長條比較圖）
- `04_comparison_table.png`（第 8 點：比較總表圖）
- `05_bfs_dfs_animation.gif`（選配：加上 `--gif` 時產生）
