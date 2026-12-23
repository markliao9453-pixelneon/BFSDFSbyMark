#!/usr/bin/env python3
"""
資料結構期末報告：BFS 與 DFS 迷宮搜尋視覺化與比較作圖工具

支援透過 .txt 檔案串接：
  1) Python 地圖隊友 -> 輸出 map.txt
  2) C 語言演算法隊友 -> 讀取 map.txt，輸出 result.txt（或分開輸出 bfs_result.txt、dfs_result.txt）
  3) 本作圖程式 -> 讀取 map.txt + result.txt，自動產出：
       - output/01_paths_side_by_side.png    （第 7 點：兩者路徑並排 + 路徑長度 + 走訪格數）
       - output/02_traversal_heatmap.png     （第 8 點：走訪順序熱力圖）
       - output/03_metrics_comparison.png    （第 7/8 點：路徑長度與走訪格數長條比較圖）
       - output/04_comparison_table.png      （第 8 點：演算法完整比較表圖片）
       - output/report_data.js               （供 visualizer.html 互動瀏覽與動畫播放）
       - output/05_bfs_dfs_animation.gif     （加上 --gif 參數時產出同步探索動畫）

使用範例：
  python plot_results.py --map demo/sample_map.txt --result demo/sample_result.txt
  python plot_results.py --map map.txt --bfs bfs.txt --dfs dfs.txt
  python plot_results.py --map map.txt --result result.txt --gif
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")  # 無視窗環境也可直接輸出高解析度 PNG
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import font_manager
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


Point = Tuple[int, int]


@dataclass
class MapData:
    rows: int
    cols: int
    grid: List[List[int]]  # 0 = 通路, 1 = 牆壁
    start: Point
    end: Point


@dataclass
class AlgoResult:
    name: str
    visited: List[Point] = field(default_factory=list)
    path: List[Point] = field(default_factory=list)
    visited_count: Optional[int] = None
    path_length: Optional[int] = None

    def get_visited_count(self) -> int:
        if self.visited_count is not None:
            return self.visited_count
        return len(self.visited)

    def get_path_length(self, mode: str = "steps") -> int:
        """
        mode='steps': 步數（邊數 = 路徑節點數 - 1，預設）
        mode='cells': 格數（含起點與終點的路徑格子數）
        """
        if self.path:
            return max(0, len(self.path) - 1) if mode == "steps" else len(self.path)
        if self.path_length is not None:
            return self.path_length
        return 0


def setup_chinese_font() -> str:
    """自動選擇 Windows / macOS / Linux 可用的繁體中文字體，避免中文變成方框。"""
    candidates = [
        "Microsoft JhengHei",
        "Microsoft JhengHei UI",
        "PingFang TC",
        "Noto Sans CJK TC",
        "Noto Sans TC",
        "PMingLiU",
        "SimHei",
        "WenQuanYi Zen Hei",
        "Arial Unicode MS",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    chosen = "DejaVu Sans"
    for name in candidates:
        if name in available:
            chosen = name
            break
    plt.rcParams["font.sans-serif"] = [chosen, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return chosen


def _parse_tokens_from_row(line: str) -> List[str]:
    line = line.strip()
    if "," in line:
        return [t.strip() for t in line.split(",") if t.strip()]
    parts = line.split()
    if len(parts) > 1:
        return parts
    # 緊湊格式，例如 "#####" 或 "11001"
    return list(line)


def parse_map_txt(path: Path) -> MapData:
    """
    彈性讀取地圖檔案，支援以下常見格式：
      1) JSON 格式：{"grid": [[...]], "start": [r, c], "end": [r, c]}
      2) 標準 TXT（首行 ROWS COLS，空格或逗號分隔，或緊湊字元）：
           1 / # = 牆壁
           0 / . = 通路
           S / s / 2 = 起點
           E / e / G / g / 3 = 終點
      3) 選擇性座標標頭：
           START: r c / END: r c 或第二行 4 個整數 "sr sc er ec"
    """
    raw = path.read_text(encoding="utf-8-sig").strip()
    if raw.startswith("{"):
        obj = json.loads(raw)
        grid = [[1 if str(v) in ("1", "#") else 0 for v in row] for row in obj["grid"]]
        rows, cols = len(grid), len(grid[0])
        start = tuple(obj["start"])
        end = tuple(obj["end"])
        return MapData(rows=rows, cols=cols, grid=grid, start=start, end=end)

    lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("//")]
    start: Optional[Point] = None
    end: Optional[Point] = None

    # 過濾鍵值標頭（例如 START: 1 1）
    grid_lines: List[str] = []
    for idx, ln in enumerate(lines):
        m_start = re.match(r"^(?:START|起點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$", ln, re.I)
        m_end = re.match(r"^(?:END|GOAL|終點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$", ln, re.I)
        if m_start:
            start = (int(m_start.group(1)), int(m_start.group(2)))
            continue
        if m_end:
            end = (int(m_end.group(1)), int(m_end.group(2)))
            continue
        grid_lines.append(ln)

    # 檢查首行是否為 "ROWS COLS"
    expected_rows: Optional[int] = None
    if grid_lines:
        first_parts = grid_lines[0].split()
        if len(first_parts) == 2 and all(p.isdigit() for p in first_parts):
            expected_rows = int(first_parts[0])
            grid_lines = grid_lines[1:]

    # 檢查下一行是否為 "sr sc er ec"
    if grid_lines:
        maybe_se = grid_lines[0].split()
        if (
            len(maybe_se) == 4
            and all(p.isdigit() for p in maybe_se)
            and (expected_rows is None or len(grid_lines) - 1 == expected_rows)
        ):
            start = (int(maybe_se[0]), int(maybe_se[1]))
            end = (int(maybe_se[2]), int(maybe_se[3]))
            grid_lines = grid_lines[1:]

    grid: List[List[int]] = []
    for r, ln in enumerate(grid_lines):
        tokens = _parse_tokens_from_row(ln)
        row_vals: List[int] = []
        for c, tok in enumerate(tokens):
            ch = tok[0]
            if ch in ("1", "#"):
                row_vals.append(1)
            elif ch in ("S", "s", "2"):
                row_vals.append(0)
                start = (r, c)
            elif ch in ("E", "e", "G", "g", "3"):
                row_vals.append(0)
                end = (r, c)
            else:
                row_vals.append(0)
        grid.append(row_vals)

    if not grid:
        raise ValueError(f"地圖檔案沒有有效的網格資料：{path}")

    rows = len(grid)
    cols = len(grid[0])

    # 若檔案沒特別標記起終點，預設取第一個與最後一個通路格
    if start is None or end is None:
        open_cells = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == 0]
        if start is None and open_cells:
            start = open_cells[0]
        if end is None and open_cells:
            end = open_cells[-1]

    if start is None or end is None:
        raise ValueError("地圖中找不到起點或終點，請在地圖中標記 S 與 E（或 2 與 3）。")

    return MapData(rows=rows, cols=cols, grid=grid, start=start, end=end)


def _extract_points(text: str) -> List[Point]:
    """從文字中擷取座標序列，支援 (r,c)、r,c 或每行一組 r c。"""
    pts: List[Point] = []
    # 先匹配括號格式 (r,c) 或 (r, c)
    paren_matches = re.findall(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", text)
    if paren_matches:
        return [(int(r), int(c)) for r, c in paren_matches]

    # 匹配逗號格式 r,c
    comma_matches = re.findall(r"(-?\d+)\s*,\s*(-?\d+)", text)
    if comma_matches:
        return [(int(r), int(c)) for r, c in comma_matches]

    # 匹配空白分隔的成對整數
    nums = [int(x) for x in re.findall(r"-?\d+", text)]
    for i in range(0, len(nums) - 1, 2):
        pts.append((nums[i], nums[i + 1]))
    return pts


def _parse_marked_grid_block(lines: Sequence[str], map_data: Optional[MapData]) -> Tuple[List[Point], List[Point]]:
    """
    若隊友 C 程式是直接印出「標記後的迷宮圖」（例如 * 代表路徑、v 或 . 代表走訪過），
    自動將標記格還原為 visited 與 path 座標。
    """
    visited: List[Point] = []
    path: List[Point] = []
    for r, ln in enumerate(lines):
        tokens = _parse_tokens_from_row(ln)
        for c, tok in enumerate(tokens):
            ch = tok[0]
            if ch in ("*", "P", "p", "+"):
                path.append((r, c))
                visited.append((r, c))
            elif ch in ("v", "V", "x", "X", "."):
                visited.append((r, c))
            elif ch in ("S", "s", "E", "e"):
                path.append((r, c))
                visited.append((r, c))
    if map_data and path:
        # 嘗試把起點排到最前、終點排到最後
        if map_data.start in path:
            path.remove(map_data.start)
            path.insert(0, map_data.start)
        if map_data.end in path:
            path.remove(map_data.end)
            path.append(map_data.end)
    return visited, path


def parse_result_txt(path: Path, map_data: Optional[MapData] = None) -> Tuple[AlgoResult, AlgoResult]:
    """
    解析單一結果檔（同時包含 BFS 與 DFS 的輸出），支援：
      1) JSON 格式：{"bfs": {"visited": [...], "path": [...]}, "dfs": {...}}
      2) 標準 TXT 格式（推薦給 C 語言隊友）：
           BFS_VISITED: (1,1) (1,2) ...
           BFS_PATH: (1,1) (1,2) ...
           BFS_VISITED_COUNT: 90
           BFS_PATH_LENGTH: 24
           DFS_VISITED: ...
           DFS_PATH: ...
           DFS_VISITED_COUNT: ...
           DFS_PATH_LENGTH: ...
      3) 區塊格式（[BFS] ... [DFS] ...，包含座標行或標記迷宮圖）
    """
    raw = path.read_text(encoding="utf-8-sig").strip()
    if raw.startswith("{"):
        obj = json.loads(raw)
        bfs_obj = obj.get("bfs") or obj.get("BFS") or {}
        dfs_obj = obj.get("dfs") or obj.get("DFS") or {}
        bfs = AlgoResult(
            name="BFS",
            visited=[tuple(p) for p in bfs_obj.get("visited", [])],
            path=[tuple(p) for p in bfs_obj.get("path", [])],
            visited_count=bfs_obj.get("visited_count"),
            path_length=bfs_obj.get("path_length"),
        )
        dfs = AlgoResult(
            name="DFS",
            visited=[tuple(p) for p in dfs_obj.get("visited", [])],
            path=[tuple(p) for p in dfs_obj.get("path", [])],
            visited_count=dfs_obj.get("visited_count"),
            path_length=dfs_obj.get("path_length"),
        )
        return bfs, dfs

    bfs = AlgoResult(name="BFS")
    dfs = AlgoResult(name="DFS")
    results = {"BFS": bfs, "DFS": dfs}

    # 支援跨行 key: value
    current_algo: Optional[str] = None
    current_field: Optional[str] = None
    section_grid_lines: Dict[str, List[str]] = {"BFS": [], "DFS": []}

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//") or line.startswith("#--"):
            continue

        # 區塊標題 [BFS] / === BFS ===
        sec_m = re.match(r"^[\[\=\-\s]*(BFS|DFS)[\]\=\-\s]*$", line, re.I)
        if sec_m:
            current_algo = sec_m.group(1).upper()
            current_field = None
            continue

        # 鍵值格式，例如 BFS_VISITED: ... 或 VISITED: ...
        kv_m = re.match(
            r"^(?:(BFS|DFS)[_\s\-]*)?(VISITED_COUNT|PATH_LENGTH|VISITED|PATH)\s*[:=]\s*(.*)$",
            line,
            re.I,
        )
        if kv_m:
            algo_key = (kv_m.group(1) or current_algo or "").upper()
            field_key = kv_m.group(2).upper()
            val_str = kv_m.group(3).strip()
            if algo_key in results:
                current_algo = algo_key
                current_field = field_key
                target = results[algo_key]
                if field_key == "VISITED":
                    target.visited.extend(_extract_points(val_str))
                elif field_key == "PATH":
                    target.path.extend(_extract_points(val_str))
                elif field_key == "VISITED_COUNT":
                    m_num = re.search(r"\d+", val_str)
                    if m_num:
                        target.visited_count = int(m_num.group(0))
                elif field_key == "PATH_LENGTH":
                    m_num = re.search(r"\d+", val_str)
                    if m_num:
                        target.path_length = int(m_num.group(0))
            continue

        # 延續上一行的座標列表
        if current_algo and current_field in ("VISITED", "PATH"):
            pts = _extract_points(line)
            if pts:
                if current_field == "VISITED":
                    results[current_algo].visited.extend(pts)
                else:
                    results[current_algo].path.extend(pts)
                continue

        # 否則收集為可能的標記迷宮區塊
        if current_algo:
            section_grid_lines[current_algo].append(line)

    # 若座標為空但有標記迷宮區塊，嘗試解析標記迷宮
    for key in ("BFS", "DFS"):
        res = results[key]
        if not res.path and not res.visited and section_grid_lines[key]:
            v, p = _parse_marked_grid_block(section_grid_lines[key], map_data)
            res.visited = v
            res.path = p

    return bfs, dfs


def parse_single_algo_txt(path: Path, algo_name: str, map_data: Optional[MapData] = None) -> AlgoResult:
    """解析單獨只放 BFS 或只放 DFS 的 .txt 結果檔。"""
    text = f"[{algo_name.upper()}]\n" + path.read_text(encoding="utf-8-sig")
    tmp_bfs, tmp_dfs = _parse_result_text(text, map_data)
    return tmp_bfs if algo_name.upper() == "BFS" else tmp_dfs


def _parse_result_text(raw: str, map_data: Optional[MapData]) -> Tuple[AlgoResult, AlgoResult]:
    bfs = AlgoResult(name="BFS")
    dfs = AlgoResult(name="DFS")
    results = {"BFS": bfs, "DFS": dfs}
    current_algo: Optional[str] = None
    current_field: Optional[str] = None
    section_grid_lines: Dict[str, List[str]] = {"BFS": [], "DFS": []}

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        sec_m = re.match(r"^[\[\=\-\s]*(BFS|DFS)[\]\=\-\s]*$", line, re.I)
        if sec_m:
            current_algo = sec_m.group(1).upper()
            current_field = None
            continue
        kv_m = re.match(
            r"^(?:(BFS|DFS)[_\s\-]*)?(VISITED_COUNT|PATH_LENGTH|VISITED|PATH)\s*[:=]\s*(.*)$",
            line,
            re.I,
        )
        if kv_m:
            algo_key = (kv_m.group(1) or current_algo or "").upper()
            field_key = kv_m.group(2).upper()
            val_str = kv_m.group(3).strip()
            if algo_key in results:
                current_algo = algo_key
                current_field = field_key
                target = results[algo_key]
                if field_key == "VISITED":
                    target.visited.extend(_extract_points(val_str))
                elif field_key == "PATH":
                    target.path.extend(_extract_points(val_str))
                elif field_key == "VISITED_COUNT":
                    m_num = re.search(r"\d+", val_str)
                    if m_num:
                        target.visited_count = int(m_num.group(0))
                elif field_key == "PATH_LENGTH":
                    m_num = re.search(r"\d+", val_str)
                    if m_num:
                        target.path_length = int(m_num.group(0))
            continue
        if current_algo and current_field in ("VISITED", "PATH"):
            pts = _extract_points(line)
            if pts:
                if current_field == "VISITED":
                    results[current_algo].visited.extend(pts)
                else:
                    results[current_algo].path.extend(pts)
                continue
        if current_algo:
            section_grid_lines[current_algo].append(line)

    for key in ("BFS", "DFS"):
        res = results[key]
        if not res.path and not res.visited and section_grid_lines[key]:
            v, p = _parse_marked_grid_block(section_grid_lines[key], map_data)
            res.visited = v
            res.path = p
    return bfs, dfs


def _draw_base_maze(ax, map_data: MapData, visited_cells: Sequence[Point], visited_color: str) -> None:
    """繪製單一迷宮底圖（牆壁、通路、已走訪格子、網格線）。"""
    rows, cols = map_data.rows, map_data.cols
    # RGB 底圖
    img = np.ones((rows, cols, 3), dtype=float)
    # 淺灰通路底色 #F8FAFC
    img[:, :] = [0.973, 0.980, 0.988]

    # 牆壁顏色 #1E293B (深藍灰)
    for r in range(rows):
        for c in range(cols):
            if map_data.grid[r][c] == 1:
                img[r, c] = [0.118, 0.161, 0.231]

    # 已走訪格子著色
    vc_rgb = matplotlib.colors.to_rgb(visited_color)
    for r, c in visited_cells:
        if 0 <= r < rows and 0 <= c < cols and map_data.grid[r][c] == 0:
            img[r, c] = vc_rgb

    ax.imshow(img, interpolation="nearest", aspect="equal")

    # 細緻網格線
    ax.set_xticks(np.arange(-0.5, cols, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, rows, 1), minor=True)
    ax.grid(which="minor", color="#CBD5E1", linestyle="-", linewidth=0.55, alpha=0.7)
    ax.tick_params(which="both", bottom=False, left=False, labelbottom=False, labelleft=False)
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")
        spine.set_linewidth(1.4)


def _draw_path_and_markers(
    ax,
    map_data: MapData,
    path: Sequence[Point],
    path_color: str,
    cell_highlight: str,
) -> None:
    """在迷宮上繪製最終路徑與起點 S / 終點 E。"""
    # 路徑格底色強調
    for r, c in path:
        rect = mpatches.Rectangle(
            (c - 0.5, r - 0.5),
            1.0,
            1.0,
            facecolor=cell_highlight,
            edgecolor="none",
            alpha=0.55,
            zorder=2,
        )
        ax.add_patch(rect)

    # 路徑折線
    if len(path) >= 2:
        xs = [c for _, c in path]
        ys = [r for r, _ in path]
        ax.plot(
            xs,
            ys,
            color=path_color,
            linewidth=3.2,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=4,
        )
        # 適度加上行進方向箭頭
        step_arrow = max(2, len(path) // 10)
        for i in range(0, len(path) - 1, step_arrow):
            r0, c0 = path[i]
            r1, c1 = path[i + 1]
            ax.annotate(
                "",
                xy=(c0 + (c1 - c0) * 0.65, r0 + (r1 - r0) * 0.65),
                xytext=(c0 + (c1 - c0) * 0.2, r0 + (r1 - r0) * 0.2),
                arrowprops=dict(arrowstyle="-|>", color=path_color, lw=1.6, mutation_scale=10),
                zorder=5,
            )

    # 起點 S 與終點 E
    sr, sc = map_data.start
    er, ec = map_data.end
    font_sz = max(7, min(12, int(170 / max(map_data.rows, map_data.cols))))

    ax.add_patch(
        mpatches.Circle((sc, sr), radius=0.36, facecolor="#10B981", edgecolor="#FFFFFF", linewidth=1.6, zorder=6)
    )
    ax.text(sc, sr, "S", color="white", ha="center", va="center", fontweight="bold", fontsize=font_sz, zorder=7)

    ax.add_patch(
        mpatches.Circle((ec, er), radius=0.36, facecolor="#EF4444", edgecolor="#FFFFFF", linewidth=1.6, zorder=6)
    )
    ax.text(ec, er, "E", color="white", ha="center", va="center", fontweight="bold", fontsize=font_sz, zorder=7)


def plot_paths_side_by_side(
    map_data: MapData,
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    length_mode: str = "steps",
    dpi: int = 300,
    title_prefix: str = "BFS 與 DFS 迷宮路徑搜尋結果並排比較",
) -> None:
    """【圖 1】對應報告第 7 點：兩者找到的路徑並排，附路徑長度和走訪格數。"""
    unit = "步" if length_mode == "steps" else "格"
    bfs_len = bfs.get_path_length(length_mode)
    dfs_len = dfs.get_path_length(length_mode)
    bfs_vis = bfs.get_visited_count()
    dfs_vis = dfs.get_visited_count()

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 6.8), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")

    configs = [
        (
            axes[0],
            bfs,
            "BFS 廣度優先搜尋（使用佇列 Queue）",
            "#BAE6FD",  # 已走訪：淺天藍
            "#38BDF8",  # 路徑格底色
            "#0284C7",  # 路徑線：深藍
            bfs_len,
            bfs_vis,
            "保證最短路徑 ✓",
            "#0369A1",
            "#F0F9FF",
        ),
        (
            axes[1],
            dfs,
            "DFS 深度優先搜尋（使用堆疊 Stack）",
            "#FED7AA",  # 已走訪：淺暖橘
            "#FDBA74",  # 路徑格底色
            "#EA580C",  # 路徑線：深橘紅
            dfs_len,
            dfs_vis,
            "不保證最短路徑" if dfs_len > bfs_len else "此例與最短路徑相同",
            "#C2410C",
            "#FFF7ED",
        ),
    ]

    for ax, res, subtitle, vis_col, hl_col, line_col, plen, vcnt, badge, badge_fg, badge_bg in configs:
        _draw_base_maze(ax, map_data, res.visited, vis_col)
        _draw_path_and_markers(ax, map_data, res.path, line_col, hl_col)
        ax.set_title(subtitle, fontsize=13.5, fontweight="bold", color="#0F172A", pad=12)

        # 下方數據資訊卡
        stats_text = f"路徑長度：{plen} {unit}    ｜    走訪格數：{vcnt} 格    ｜    {badge}"
        ax.text(
            0.5,
            -0.065,
            stats_text,
            transform=ax.transAxes,
            ha="center",
            va="top",
            fontsize=11,
            fontweight="bold",
            color=badge_fg,
            bbox=dict(boxstyle="round,pad=0.45", facecolor=badge_bg, edgecolor=line_col, linewidth=1.2),
        )

    fig.suptitle(
        f"{title_prefix}（地圖大小：{map_data.rows} × {map_data.cols}）",
        fontsize=15.5,
        fontweight="bold",
        color="#0F172A",
        y=0.97,
    )

    # 共用圖例
    legend_handles = [
        mpatches.Patch(facecolor="#1E293B", edgecolor="#334155", label="牆壁"),
        mpatches.Patch(facecolor="#F8FAFC", edgecolor="#CBD5E1", label="未走訪通路"),
        mpatches.Patch(facecolor="#BAE6FD", edgecolor="#0284C7", label="BFS 走訪區域"),
        mpatches.Patch(facecolor="#FED7AA", edgecolor="#EA580C", label="DFS 走訪區域"),
        mpatches.Patch(facecolor="#10B981", edgecolor="#059669", label="起點 (S)"),
        mpatches.Patch(facecolor="#EF4444", edgecolor="#DC2626", label="終點 (E)"),
    ]
    fig.legend(
        handles=legend_handles,
        loc="lower center",
        ncol=6,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        fontsize=9.8,
        bbox_to_anchor=(0.5, 0.015),
    )

    plt.subplots_adjust(left=0.04, right=0.96, top=0.87, bottom=0.14, wspace=0.12)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def plot_traversal_heatmap(
    map_data: MapData,
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    dpi: int = 300,
) -> None:
    """【圖 2】對應報告第 8 點：走訪順序熱力圖（呈現 BFS 一圈一圈 vs DFS 一路深入回溯）。"""
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 6.5), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")

    bfs_cmap = LinearSegmentedColormap.from_list("bfs_order", ["#E0F2FE", "#38BDF8", "#0369A1", "#1E3A8A"])
    dfs_cmap = LinearSegmentedColormap.from_list("dfs_order", ["#FEF3C7", "#FBBF24", "#EA580C", "#7C2D12"])

    panels = [
        (axes[0], bfs, "BFS 走訪順序（由近到遠、分層向外擴散）", bfs_cmap, "#0F172A"),
        (axes[1], dfs, "DFS 走訪順序（沿單一分支深入，遇死路再回溯）", dfs_cmap, "#0F172A"),
    ]

    show_numbers = max(map_data.rows, map_data.cols) <= 18
    num_fontsize = max(5.5, min(8.0, 105 / max(map_data.rows, map_data.cols)))

    for ax, res, subtitle, cmap, path_col in panels:
        rows, cols = map_data.rows, map_data.cols
        order_grid = np.full((rows, cols), np.nan, dtype=float)
        for idx, (r, c) in enumerate(res.visited, start=1):
            if 0 <= r < rows and 0 <= c < cols:
                order_grid[r, c] = idx

        # 背景底圖（牆壁深灰、未走訪淺灰）
        bg = np.ones((rows, cols, 3), dtype=float)
        bg[:, :] = [0.95, 0.96, 0.98]
        for r in range(rows):
            for c in range(cols):
                if map_data.grid[r][c] == 1:
                    bg[r, c] = [0.118, 0.161, 0.231]
        ax.imshow(bg, interpolation="nearest", aspect="equal")

        vmax = max(1, len(res.visited))
        im = ax.imshow(order_grid, cmap=cmap, vmin=1, vmax=vmax, interpolation="nearest", aspect="equal")
        cbar = fig.colorbar(im, ax=ax, fraction=0.042, pad=0.03)
        cbar.set_label("走訪次序（第幾步被探索）", fontsize=9.5, color="#334155")

        if show_numbers:
            for idx, (r, c) in enumerate(res.visited, start=1):
                if (r, c) == map_data.start or (r, c) == map_data.end:
                    continue
                text_color = "#FFFFFF" if idx > vmax * 0.52 else "#0F172A"
                ax.text(c, r, str(idx), ha="center", va="center", fontsize=num_fontsize, color=text_color, fontweight="bold")

        # 疊加最終路徑虛線與起終點
        if len(res.path) >= 2:
            xs = [c for _, c in res.path]
            ys = [r for r, _ in res.path]
            ax.plot(xs, ys, color="#FFFFFF", linewidth=4.2, alpha=0.85, zorder=4)
            ax.plot(xs, ys, color=path_col, linewidth=2.2, linestyle="--", zorder=5)

        sr, sc = map_data.start
        er, ec = map_data.end
        ax.add_patch(mpatches.Circle((sc, sr), 0.36, facecolor="#10B981", edgecolor="#FFFFFF", lw=1.4, zorder=6))
        ax.text(sc, sr, "S", color="white", ha="center", va="center", fontweight="bold", fontsize=9, zorder=7)
        ax.add_patch(mpatches.Circle((ec, er), 0.36, facecolor="#EF4444", edgecolor="#FFFFFF", lw=1.4, zorder=6))
        ax.text(ec, er, "E", color="white", ha="center", va="center", fontweight="bold", fontsize=9, zorder=7)

        ax.set_xticks(np.arange(-0.5, cols, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, rows, 1), minor=True)
        ax.grid(which="minor", color="#94A3B8", linestyle="-", linewidth=0.4, alpha=0.5)
        ax.tick_params(which="both", bottom=False, left=False, labelbottom=False, labelleft=False)
        ax.set_title(subtitle, fontsize=12.5, fontweight="bold", color="#0F172A", pad=10)

    fig.suptitle("BFS 與 DFS 走訪順序熱力圖（顏色越深代表越晚走訪；虛線為最終路徑）", fontsize=14.5, fontweight="bold", y=0.97)
    plt.subplots_adjust(left=0.03, right=0.95, top=0.86, bottom=0.06, wspace=0.18)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def plot_metrics_comparison(
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    length_mode: str = "steps",
    dpi: int = 300,
) -> None:
    """【圖 3】量化指標並排長條圖（路徑長度、走訪格數）。"""
    unit = "步" if length_mode == "steps" else "格"
    bfs_len = bfs.get_path_length(length_mode)
    dfs_len = dfs.get_path_length(length_mode)
    bfs_vis = bfs.get_visited_count()
    dfs_vis = dfs.get_visited_count()

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.8), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")

    charts = [
        (axes[0], f"找到的路徑長度（{unit}）", [bfs_len, dfs_len], unit, "越小代表路徑越短（BFS 保證最佳）"),
        (axes[1], "總走訪格數（格）", [bfs_vis, dfs_vis], "格", "代表探索過程拜訪過的節點總數"),
    ]

    for ax, title, vals, u, note in charts:
        bars = ax.bar(
            ["BFS\n(廣度優先)", "DFS\n(深度優先)"],
            vals,
            color=["#0284C7", "#EA580C"],
            width=0.52,
            edgecolor="#0F172A",
            linewidth=0.8,
        )
        max_v = max(vals) if max(vals) > 0 else 1
        ax.set_ylim(0, max_v * 1.25)
        ax.set_title(title, fontsize=13, fontweight="bold", color="#0F172A", pad=12)
        ax.grid(axis="y", linestyle="--", alpha=0.45, color="#94A3B8")
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + max_v * 0.03,
                f"{v} {u}",
                ha="center",
                va="bottom",
                fontsize=12.5,
                fontweight="bold",
                color="#0F172A",
            )
        ax.set_xlabel(note, fontsize=9.8, color="#475569", labelpad=8)

    fig.suptitle("BFS 與 DFS 實測效能數據對比", fontsize=14.5, fontweight="bold", color="#0F172A", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.92])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def plot_comparison_table(
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    length_mode: str = "steps",
    dpi: int = 300,
) -> None:
    """【圖 4】對應報告第 8 點：比較總表圖片（可直接貼進簡報）。"""
    unit = "步" if length_mode == "steps" else "格"
    bfs_len = bfs.get_path_length(length_mode)
    dfs_len = dfs.get_path_length(length_mode)
    bfs_vis = bfs.get_visited_count()
    dfs_vis = dfs.get_visited_count()

    rows_data = [
        ["核心資料結構", "佇列 Queue（先進先出 FIFO）", "堆疊 Stack（後進先出 LIFO）或遞迴"],
        ["走訪順序", "由起點分層向外擴散（先近後遠，一圈一圈）", "沿單一分支一路深入到底，遇死路再回溯"],
        ["是否保證最短路徑", "是（在無權重圖／每步成本相同時保證最短）", "否（找到第一條可行路徑即結束，常非最短）"],
        ["時間複雜度", "O(V + E)（網格迷宮為 O(R × C)）", "O(V + E)（網格迷宮為 O(R × C)）"],
        ["空間複雜度", "O(V)（佇列可能同時存整層節點，較耗記憶體）", "O(h) ~ O(V)（只需存當前路徑深度，通常較省）"],
        ["本次實測結果", f"路徑長度：{bfs_len} {unit} ／ 走訪格數：{bfs_vis} 格", f"路徑長度：{dfs_len} {unit} ／ 走訪格數：{dfs_vis} 格"],
        ["適用情境", "最短路徑、迷宮最短步數、導航、社交網路層級", "連通性檢測、拓撲排序、回溯求解、列出所有路徑"],
    ]

    fig, ax = plt.subplots(figsize=(13.2, 5.4), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")
    ax.axis("off")

    table = ax.table(
        cellText=rows_data,
        colLabels=["比較項目", "BFS（廣度優先搜尋）", "DFS（深度優先搜尋）"],
        colWidths=[0.20, 0.40, 0.40],
        loc="center",
        cellLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10.8)
    table.scale(1, 2.05)

    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#CBD5E1")
        cell.set_linewidth(0.9)
        if r == 0:
            bg = "#0F172A" if c == 0 else ("#0284C7" if c == 1 else "#EA580C")
            cell.set_facecolor(bg)
            cell.set_text_props(color="#FFFFFF", fontweight="bold", ha="center")
        else:
            if c == 0:
                cell.set_facecolor("#F1F5F9")
                cell.set_text_props(color="#0F172A", fontweight="bold")
            elif r == 6:
                cell.set_facecolor("#E0F2FE" if c == 1 else "#FFEDD5")
                cell.set_text_props(color="#0F172A", fontweight="bold")
            else:
                cell.set_facecolor("#FFFFFF" if r % 2 == 1 else "#F8FAFC")
                cell.set_text_props(color="#1E293B")

    ax.set_title("BFS 與 DFS 演算法特性與實測比較表", fontsize=15, fontweight="bold", color="#0F172A", pad=12)
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def plot_animation_gif(
    map_data: MapData,
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    fps: int = 12,
) -> None:
    """【選配圖 5】同步走訪動畫 GIF，適合放進簡報播放。"""
    max_steps = max(len(bfs.visited), len(dfs.visited), 1)
    # 最多取約 90 幀，避免超大迷宮 GIF 檔案過大
    stride = max(1, max_steps // 90)
    frames = list(range(1, max_steps + 1, stride))
    if frames[-1] != max_steps:
        frames.append(max_steps)
    # 結尾多停留幾幀展示最終路徑
    frames.extend([max_steps + 1] * (fps * 2))

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.8), dpi=130)
    fig.patch.set_facecolor("#FFFFFF")

    def update(frame_val: int):
        show_final = frame_val > max_steps
        step = min(frame_val, max_steps)

        for ax, res, title, vcol, lcol, hcol in [
            (axes[0], bfs, "BFS 廣度優先搜尋", "#BAE6FD", "#0284C7", "#38BDF8"),
            (axes[1], dfs, "DFS 深度優先搜尋", "#FED7AA", "#EA580C", "#FDBA74"),
        ]:
            ax.clear()
            cur_visited = res.visited[: min(step, len(res.visited))]
            _draw_base_maze(ax, map_data, cur_visited, vcol)
            if show_final or step >= len(res.visited):
                _draw_path_and_markers(ax, map_data, res.path, lcol, hcol)
            else:
                _draw_path_and_markers(ax, map_data, [], lcol, hcol)
                if cur_visited:
                    cr, cc = cur_visited[-1]
                    ax.add_patch(mpatches.Circle((cc, cr), 0.34, facecolor=lcol, edgecolor="#FFFFFF", lw=1.4, zorder=8))
            ax.set_title(f"{title}（已走訪：{len(cur_visited)} 格）", fontsize=12, fontweight="bold")
        fig.suptitle(f"BFS 與 DFS 同步走訪演示（Step {step} / {max_steps}）", fontsize=13.5, fontweight="bold")

    anim = FuncAnimation(fig, update, frames=frames, interval=1000 // fps, repeat=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    anim.save(out_path, writer=PillowWriter(fps=fps))
    plt.close(fig)


def export_report_data_js(
    map_data: MapData,
    bfs: AlgoResult,
    dfs: AlgoResult,
    out_path: Path,
    length_mode: str = "steps",
) -> None:
    """輸出供 visualizer.html 自動讀取的資料檔（report_data.js）。"""
    payload = {
        "rows": map_data.rows,
        "cols": map_data.cols,
        "grid": map_data.grid,
        "start": list(map_data.start),
        "end": list(map_data.end),
        "lengthMode": length_mode,
        "bfs": {
            "visited": [list(p) for p in bfs.visited],
            "path": [list(p) for p in bfs.path],
            "visitedCount": bfs.get_visited_count(),
            "pathLength": bfs.get_path_length(length_mode),
        },
        "dfs": {
            "visited": [list(p) for p in dfs.visited],
            "path": [list(p) for p in dfs.path],
            "visitedCount": dfs.get_visited_count(),
            "pathLength": dfs.get_path_length(length_mode),
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        "window.BFS_DFS_REPORT_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="BFS / DFS 迷宮路徑視覺化與比較作圖工具")
    parser.add_argument("--map", required=True, help="地圖 .txt（或 .json）檔案路徑")
    parser.add_argument("--result", help="合併的 BFS+DFS 結果 .txt（或 .json）檔案路徑")
    parser.add_argument("--bfs", help="獨立的 BFS 結果 .txt 檔案路徑（可搭配 --dfs 使用）")
    parser.add_argument("--dfs", help="獨立的 DFS 結果 .txt 檔案路徑（可搭配 --bfs 使用）")
    parser.add_argument("--out-dir", default="output", help="輸出圖片資料夾（預設 output）")
    parser.add_argument(
        "--length-mode",
        choices=["steps", "cells"],
        default="steps",
        help="路徑長度計算方式：steps=步數（節點數-1，預設）、cells=格數（含起終點）",
    )
    parser.add_argument("--dpi", type=int, default=300, help="輸出 PNG 解析度 DPI（預設 300）")
    parser.add_argument("--title", default="BFS 與 DFS 迷宮路徑搜尋結果並排比較", help="主圖標題")
    parser.add_argument("--gif", action="store_true", help="額外產出同步走訪動畫 GIF")
    args = parser.parse_args()

    if not args.result and not (args.bfs and args.dfs):
        parser.error("請提供 --result <合併結果檔>，或同時提供 --bfs <檔> 與 --dfs <檔>。")

    font_name = setup_chinese_font()
    map_data = parse_map_txt(Path(args.map))

    if args.result:
        bfs, dfs = parse_result_txt(Path(args.result), map_data)
    else:
        bfs = parse_single_algo_txt(Path(args.bfs), "BFS", map_data)
        dfs = parse_single_algo_txt(Path(args.dfs), "DFS", map_data)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    p1 = out_dir / "01_paths_side_by_side.png"
    p2 = out_dir / "02_traversal_heatmap.png"
    p3 = out_dir / "03_metrics_comparison.png"
    p4 = out_dir / "04_comparison_table.png"
    p_js = out_dir / "report_data.js"

    plot_paths_side_by_side(map_data, bfs, dfs, p1, length_mode=args.length_mode, dpi=args.dpi, title_prefix=args.title)
    plot_traversal_heatmap(map_data, bfs, dfs, p2, dpi=args.dpi)
    plot_metrics_comparison(bfs, dfs, p3, length_mode=args.length_mode, dpi=args.dpi)
    plot_comparison_table(bfs, dfs, p4, length_mode=args.length_mode, dpi=args.dpi)
    export_report_data_js(map_data, bfs, dfs, p_js, length_mode=args.length_mode)

    unit = "步" if args.length_mode == "steps" else "格"
    print(f"[完成] 使用中文字體：{font_name}")
    print(f"[地圖] {map_data.rows} x {map_data.cols}，起點 {map_data.start}，終點 {map_data.end}")
    print(f"[BFS ] 路徑長度 = {bfs.get_path_length(args.length_mode)} {unit}，走訪格數 = {bfs.get_visited_count()} 格")
    print(f"[DFS ] 路徑長度 = {dfs.get_path_length(args.length_mode)} {unit}，走訪格數 = {dfs.get_visited_count()} 格")
    print(f"[輸出] {p1}")
    print(f"[輸出] {p2}")
    print(f"[輸出] {p3}")
    print(f"[輸出] {p4}")

    if args.gif:
        p5 = out_dir / "05_bfs_dfs_animation.gif"
        plot_animation_gif(map_data, bfs, dfs, p5)
        print(f"[輸出] {p5}")


if __name__ == "__main__":
    main()
