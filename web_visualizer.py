#!/usr/bin/env python3
"""
資料結構期末報告：BFS 與 DFS 迷宮路徑搜尋 — 瀏覽器端 Python 視覺化引擎 (Pyodide)

本模組在 GitHub Pages 網頁端由 Pyodide (CPython WebAssembly) 直接載入執行，
負責所有的 .txt 解析、Level 2 迷宮條件驗證、BFS/DFS 路線差異分析、
HTML5 Canvas 繪圖、同步走訪動畫控制與 PNG 匯出。

同時保留純 Python 核心函式，可在一般 CPython 環境直接匯入與單元測試。
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

Point = Tuple[int, int]

# 本組正式迷宮地圖（13x13，起點 S=(1,1)、終點 E=(11,11)）與 C 語言 BFS/DFS 輸出結果（直接內建寫死）
HARDCODED_MAP_TXT = """13 13
1 1 11 11
1 1 1 1 1 1 1 1 1 1 1 1 1
1 0 0 0 0 0 0 0 1 0 0 0 1
1 0 1 1 1 1 1 0 1 0 1 0 1
1 0 1 0 0 0 1 0 0 0 1 0 1
1 0 1 0 1 0 1 1 1 0 1 0 1
1 0 0 0 1 0 0 0 1 0 0 0 1
1 1 1 0 1 1 1 0 1 1 1 0 1
1 0 0 0 1 0 0 0 0 0 1 0 1
1 0 1 1 1 0 1 1 1 0 1 0 1
1 0 0 0 0 0 1 0 0 0 1 0 1
1 0 1 1 1 1 1 0 1 1 1 0 1
1 0 0 0 0 0 0 0 0 0 0 0 1
1 1 1 1 1 1 1 1 1 1 1 1 1
"""

HARDCODED_RESULT_TXT = """BFS_VISITED: (1,1) (2,1) (1,2) (3,1) (1,3) (4,1) (1,4) (5,1) (1,5) (5,2) (1,6) (5,3) (1,7) (4,3) (6,3) (2,7) (3,3) (7,3) (3,7) (3,4) (7,2) (3,8) (3,5) (7,1) (3,9) (4,5) (8,1) (2,9) (4,9) (5,5) (9,1) (1,9) (5,9) (5,6) (10,1) (9,2) (1,10) (5,10) (5,7) (11,1) (9,3) (1,11) (5,11) (6,7) (11,2) (9,4) (2,11) (4,11) (6,11) (7,7) (11,3) (9,5) (3,11) (7,11) (7,6) (7,8) (11,4) (8,5) (8,11) (7,5) (7,9) (11,5) (9,11) (8,9) (11,6) (10,11) (9,9) (11,7) (11,11)
BFS_PATH: (1,1) (1,2) (1,3) (1,4) (1,5) (1,6) (1,7) (2,7) (3,7) (3,8) (3,9) (4,9) (5,9) (5,10) (5,11) (6,11) (7,11) (8,11) (9,11) (10,11) (11,11)
BFS_VISITED_COUNT: 69
BFS_PATH_LENGTH: 20
DFS_VISITED: (1,1) (2,1) (3,1) (4,1) (5,1) (5,2) (5,3) (4,3) (3,3) (3,4) (3,5) (4,5) (5,5) (5,6) (5,7) (6,7) (7,7) (7,6) (7,5) (8,5) (9,5) (9,4) (9,3) (9,2) (9,1) (8,1) (7,1) (7,2) (7,3) (6,3) (10,1) (11,1) (11,2) (11,3) (11,4) (11,5) (11,6) (11,7) (10,7) (9,7) (9,8) (9,9) (8,9) (7,9) (7,8) (11,8) (11,9) (11,10) (11,11)
DFS_PATH: (1,1) (2,1) (3,1) (4,1) (5,1) (5,2) (5,3) (4,3) (3,3) (3,4) (3,5) (4,5) (5,5) (5,6) (5,7) (6,7) (7,7) (7,6) (7,5) (8,5) (9,5) (9,4) (9,3) (9,2) (9,1) (10,1) (11,1) (11,2) (11,3) (11,4) (11,5) (11,6) (11,7) (11,8) (11,9) (11,10) (11,11)
DFS_VISITED_COUNT: 49
DFS_PATH_LENGTH: 36
"""


# =============================================================================
# 1. 資料結構與純 Python 解析／驗證／分析核心（可於一般 CPython 單元測試）
# =============================================================================


@dataclass
class MapData:
    rows: int
    cols: int
    grid: List[List[int]]  # 0 = 通路, 1 = 牆壁
    start: Optional[Point] = None
    end: Optional[Point] = None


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

    def has_valid_path(self) -> bool:
        return bool(self.path) or bool(self.path_length and self.path_length > 0)

    def get_path_length(self, mode: str = "steps") -> int:
        if self.path:
            return max(0, len(self.path) - 1) if mode == "steps" else len(self.path)
        if self.path_length is not None:
            return self.path_length
        return 0


@dataclass
class MazeValidation:
    branch_points: List[Point]
    cycle_count: int
    has_two_paths: bool
    has_start: bool
    has_end: bool

    @property
    def is_level2_valid(self) -> bool:
        return (
            len(self.branch_points) >= 2
            and self.cycle_count >= 1
            and self.has_two_paths
            and self.has_start
            and self.has_end
        )


@dataclass
class PathDiffStats:
    shared_cells: Set[Point]
    bfs_only_cells: Set[Point]
    dfs_only_cells: Set[Point]
    bfs_len: int
    dfs_len: int
    bfs_visited: int
    dfs_visited: int


def tokenize_row(line: str) -> List[str]:
    s = line.strip()
    if "," in s:
        return [t.strip() for t in s.split(",") if t.strip()]
    parts = s.split()
    return parts if len(parts) > 1 else list(s)


def parse_map_txt(raw: str) -> MapData:
    """彈性解析 map.txt（支援標準空格、逗號、緊湊符號與 JSON）。"""
    cleaned = raw.lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("地圖檔案內容是空的。")

    if cleaned.startswith("{"):
        obj = json.loads(cleaned)
        raw_grid = obj.get("grid")
        if not isinstance(raw_grid, list) or not raw_grid:
            raise ValueError("JSON 地圖缺少有效的 grid 陣列。")
        grid = [
            [1 if str(v) in ("1", "#") else 0 for v in row]
            for row in raw_grid
        ]
        cols = max(len(r) for r in grid)
        for r in grid:
            while len(r) < cols:
                r.append(1)
        start = tuple(obj["start"]) if obj.get("start") else None
        end = tuple(obj["end"]) if obj.get("end") else None
        return MapData(rows=len(grid), cols=cols, grid=grid, start=start, end=end)

    lines = [
        ln.strip()
        for ln in cleaned.splitlines()
        if ln.strip() and not ln.strip().startswith("//")
    ]
    start: Optional[Point] = None
    end: Optional[Point] = None
    grid_lines: List[str] = []

    for ln in lines:
        m_start = re.match(
            r"^(?:START|起點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$",
            ln,
            re.IGNORECASE,
        )
        m_end = re.match(
            r"^(?:END|GOAL|終點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$",
            ln,
            re.IGNORECASE,
        )
        if m_start:
            start = (int(m_start.group(1)), int(m_start.group(2)))
            continue
        if m_end:
            end = (int(m_end.group(1)), int(m_end.group(2)))
            continue
        grid_lines.append(ln)

    expected_rows: Optional[int] = None
    if grid_lines:
        fp = grid_lines[0].split()
        if len(fp) == 2 and all(p.isdigit() for p in fp):
            expected_rows = int(fp[0])
            grid_lines = grid_lines[1:]

    if grid_lines:
        se = grid_lines[0].split()
        if (
            len(se) == 4
            and all(p.isdigit() for p in se)
            and (expected_rows is None or len(grid_lines) - 1 == expected_rows)
        ):
            start = (int(se[0]), int(se[1]))
            end = (int(se[2]), int(se[3]))
            grid_lines = grid_lines[1:]

    grid: List[List[int]] = []
    for r, ln in enumerate(grid_lines):
        tokens = tokenize_row(ln)
        if not tokens:
            continue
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
        raise ValueError("地圖中沒有有效的網格資料。")

    cols = max(len(r) for r in grid)
    for r in grid:
        while len(r) < cols:
            r.append(1)

    if start is None or end is None:
        open_cells = [
            (r, c)
            for r in range(len(grid))
            for c in range(cols)
            if grid[r][c] == 0
        ]
        if start is None and open_cells:
            start = open_cells[0]
        if end is None and open_cells:
            end = open_cells[-1]

    return MapData(rows=len(grid), cols=cols, grid=grid, start=start, end=end)


def extract_points(text: str) -> List[Point]:
    """從文字中擷取座標序列，支援 (r,c)、r,c 與成對整數。"""
    p1 = re.findall(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", text)
    if p1:
        return [(int(r), int(c)) for r, c in p1]
    p2 = re.findall(r"(-?\d+)\s*,\s*(-?\d+)", text)
    if p2:
        return [(int(r), int(c)) for r, c in p2]
    nums = [int(x) for x in re.findall(r"-?\d+", text)]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


def parse_result_txt(raw: str) -> Tuple[AlgoResult, AlgoResult]:
    """解析 C 語言輸出的 result.txt（或 JSON / 區塊格式）。"""
    cleaned = raw.lstrip("\ufeff").strip()
    if not cleaned:
        return AlgoResult(name="BFS"), AlgoResult(name="DFS")

    if cleaned.startswith("{"):
        obj = json.loads(cleaned)
        b = obj.get("bfs") or obj.get("BFS") or {}
        d = obj.get("dfs") or obj.get("DFS") or {}
        bfs = AlgoResult(
            name="BFS",
            visited=[tuple(p) for p in b.get("visited", [])],
            path=[tuple(p) for p in b.get("path", [])],
            visited_count=b.get("visited_count", b.get("visitedCount")),
            path_length=b.get("path_length", b.get("pathLength")),
        )
        dfs = AlgoResult(
            name="DFS",
            visited=[tuple(p) for p in d.get("visited", [])],
            path=[tuple(p) for p in d.get("path", [])],
            visited_count=d.get("visited_count", d.get("visitedCount")),
            path_length=d.get("path_length", d.get("pathLength")),
        )
        return bfs, dfs

    res: Dict[str, AlgoResult] = {
        "BFS": AlgoResult(name="BFS"),
        "DFS": AlgoResult(name="DFS"),
    }
    cur_algo: Optional[str] = None
    cur_field: Optional[str] = None

    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//") or line.startswith("#--"):
            continue
        sec = re.match(r"^[\[\=\-\s]*(BFS|DFS)[\]\=\-\s]*$", line, re.IGNORECASE)
        if sec:
            cur_algo = sec.group(1).upper()
            cur_field = None
            continue

        kv = re.match(
            r"^(?:(BFS|DFS)[_\s\-]*)?(VISITED_COUNT|PATH_LENGTH|VISITED|PATH)\s*[:=]\s*(.*)$",
            line,
            re.IGNORECASE,
        )
        if kv:
            algo_key = (kv.group(1) or cur_algo or "").upper()
            field_key = kv.group(2).upper()
            val = kv.group(3).strip()
            if algo_key in res:
                cur_algo = algo_key
                cur_field = field_key
                target = res[algo_key]
                if field_key == "VISITED":
                    target.visited.extend(extract_points(val))
                elif field_key == "PATH":
                    target.path.extend(extract_points(val))
                elif field_key == "VISITED_COUNT":
                    m = re.search(r"\d+", val)
                    if m:
                        target.visited_count = int(m.group(0))
                elif field_key == "PATH_LENGTH":
                    m = re.search(r"\d+", val)
                    if m:
                        target.path_length = int(m.group(0))
            continue

        if cur_algo and cur_field in ("VISITED", "PATH"):
            pts = extract_points(line)
            if pts:
                if cur_field == "VISITED":
                    res[cur_algo].visited.extend(pts)
                else:
                    res[cur_algo].path.extend(pts)

    return res["BFS"], res["DFS"]


def parse_single_algo_txt(raw: str, algo_key: str) -> AlgoResult:
    bfs, dfs = parse_result_txt(f"[{algo_key}]\n{raw}")
    return bfs if algo_key.upper() == "BFS" else dfs


def _open_neighbors(map_data: MapData, r: int, c: int) -> List[Point]:
    out: List[Point] = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < map_data.rows and 0 <= nc < map_data.cols and map_data.grid[nr][nc] == 0:
            out.append((nr, nc))
    return out


def validate_level2_maze(map_data: MapData) -> MazeValidation:
    """檢查迷宮是否符合規格書 Level 2 三大核心條件。"""
    rows, cols, grid = map_data.rows, map_data.cols, map_data.grid
    branch_points: List[Point] = []
    open_cells: Set[Point] = set()
    edge_count = 0

    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != 0:
                continue
            open_cells.add((r, c))
            nbrs = _open_neighbors(map_data, r, c)
            if len(nbrs) >= 3:
                branch_points.append((r, c))
            for nr, nc in nbrs:
                if (nr, nc) > (r, c):
                    edge_count += 1

    # 計算連通分量數量，利用圈數公式 E - V + C 判斷是否存在簡單環
    seen: Set[Point] = set()
    components = 0
    for cell in open_cells:
        if cell in seen:
            continue
        components += 1
        q = deque([cell])
        seen.add(cell)
        while q:
            cr, cc = q.popleft()
            for nxt in _open_neighbors(map_data, cr, cc):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)

    cycle_count = max(0, edge_count - len(open_cells) + components)

    # 檢查 S -> E 至少有 2 種不同簡單路徑：
    # 先用 BFS 找一條路徑 P1，再逐一嘗試移除 P1 上的每條邊，看是否仍能從 S 到達 E。
    has_start = map_data.start is not None
    has_end = map_data.end is not None
    has_two_paths = False

    if has_start and has_end and map_data.start in open_cells and map_data.end in open_cells:
        p1 = _find_shortest_path(map_data, blocked_edge=None)
        if p1 and len(p1) >= 2:
            for i in range(len(p1) - 1):
                edge = (p1[i], p1[i + 1])
                p2 = _find_shortest_path(map_data, blocked_edge=edge)
                if p2 is not None:
                    has_two_paths = True
                    break

    return MazeValidation(
        branch_points=branch_points,
        cycle_count=cycle_count,
        has_two_paths=has_two_paths,
        has_start=has_start,
        has_end=has_end,
    )


def _find_shortest_path(
    map_data: MapData,
    blocked_edge: Optional[Tuple[Point, Point]] = None,
) -> Optional[List[Point]]:
    if map_data.start is None or map_data.end is None:
        return None
    start, end = map_data.start, map_data.end
    q = deque([start])
    parent: Dict[Point, Optional[Point]] = {start: None}

    while q:
        cur = q.popleft()
        if cur == end:
            path: List[Point] = []
            node: Optional[Point] = end
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            return path
        for nxt in _open_neighbors(map_data, cur[0], cur[1]):
            if blocked_edge is not None and (
                (cur == blocked_edge[0] and nxt == blocked_edge[1])
                or (cur == blocked_edge[1] and nxt == blocked_edge[0])
            ):
                continue
            if nxt not in parent:
                parent[nxt] = cur
                q.append(nxt)
    return None


def solve_bfs_dfs_python(map_data: MapData) -> Tuple[AlgoResult, AlgoResult]:
    """
    內建 Python 版 BFS / DFS 搜尋（與 demo/demo_bfs_dfs.c 相同邏輯與方向順序），
    供使用者僅上傳新地圖 map.txt 時一鍵試跑預覽；正式報告仍以載入 C 程式輸出的 result.txt 為主。
    """
    if map_data.start is None or map_data.end is None:
        raise ValueError("地圖缺少起點 (S) 或終點 (E)。")

    start, end = map_data.start, map_data.end
    rows, cols, grid = map_data.rows, map_data.cols, map_data.grid

    # --- BFS (Queue: 上、下、左、右) ---
    q = deque([start])
    bfs_seen: Set[Point] = {start}
    bfs_parent: Dict[Point, Optional[Point]] = {start: None}
    bfs_visited: List[Point] = []
    bfs_found = False

    while q:
        cur = q.popleft()
        bfs_visited.append(cur)
        if cur == end:
            bfs_found = True
            break
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = cur[0] + dr, cur[1] + dc
            nxt = (nr, nc)
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0 and nxt not in bfs_seen:
                bfs_seen.add(nxt)
                bfs_parent[nxt] = cur
                q.append(nxt)

    bfs_path: List[Point] = []
    if bfs_found:
        node: Optional[Point] = end
        while node is not None:
            bfs_path.append(node)
            node = bfs_parent[node]
        bfs_path.reverse()

    bfs_res = AlgoResult(
        name="BFS",
        visited=bfs_visited,
        path=bfs_path,
        visited_count=len(bfs_visited),
        path_length=max(0, len(bfs_path) - 1) if bfs_path else 0,
    )

    # --- DFS (Stack: 推入 右、下、左、上 -> 優先彈出 上、左、下、右，與 demo_bfs_dfs.c 一致) ---
    stack: List[Point] = [start]
    dfs_seen: Set[Point] = set()
    dfs_parent: Dict[Point, Optional[Point]] = {start: None}
    dfs_visited: List[Point] = []
    dfs_found = False

    while stack:
        cur = stack.pop()
        if cur in dfs_seen:
            continue
        dfs_seen.add(cur)
        dfs_visited.append(cur)
        if cur == end:
            dfs_found = True
            break
        for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            nr, nc = cur[0] + dr, cur[1] + dc
            nxt = (nr, nc)
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0 and nxt not in dfs_seen:
                dfs_parent[nxt] = cur
                stack.append(nxt)

    dfs_path: List[Point] = []
    if dfs_found:
        node = end
        while node is not None:
            dfs_path.append(node)
            node = dfs_parent.get(node)
        dfs_path.reverse()

    dfs_res = AlgoResult(
        name="DFS",
        visited=dfs_visited,
        path=dfs_path,
        visited_count=len(dfs_visited),
        path_length=max(0, len(dfs_path) - 1) if dfs_path else 0,
    )

    return bfs_res, dfs_res


def analyze_path_diff(
    bfs: AlgoResult,
    dfs: AlgoResult,
    length_mode: str = "steps",
) -> PathDiffStats:
    bfs_set = set(bfs.path)
    dfs_set = set(dfs.path)
    return PathDiffStats(
        shared_cells=bfs_set & dfs_set,
        bfs_only_cells=bfs_set - dfs_set,
        dfs_only_cells=dfs_set - bfs_set,
        bfs_len=bfs.get_path_length(length_mode),
        dfs_len=dfs.get_path_length(length_mode),
        bfs_visited=bfs.get_visited_count(),
        dfs_visited=dfs.get_visited_count(),
    )


def format_result_txt(bfs: AlgoResult, dfs: AlgoResult) -> str:
    def fmt_pts(pts: Sequence[Point]) -> str:
        return " ".join(f"({r},{c})" for r, c in pts)

    lines = [
        f"BFS_VISITED: {fmt_pts(bfs.visited)}",
        f"BFS_PATH: {fmt_pts(bfs.path)}",
        f"BFS_VISITED_COUNT: {bfs.get_visited_count()}",
        f"BFS_PATH_LENGTH: {bfs.get_path_length('steps')}",
        f"DFS_VISITED: {fmt_pts(dfs.visited)}",
        f"DFS_PATH: {fmt_pts(dfs.path)}",
        f"DFS_VISITED_COUNT: {dfs.get_visited_count()}",
        f"DFS_PATH_LENGTH: {dfs.get_path_length('steps')}",
    ]
    return "\n".join(lines) + "\n"


def lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> str:
    r = round(c1[0] + (c2[0] - c1[0]) * t)
    g = round(c1[1] + (c2[1] - c1[1]) * t)
    b = round(c1[2] + (c2[2] - c1[2]) * t)
    return f"rgb({r},{g},{b})"


def heat_color(algo_type: str, ratio: float) -> str:
    stops = (
        [(224, 242, 254), (56, 189, 248), (3, 105, 161), (30, 58, 138)]
        if algo_type == "bfs"
        else [(254, 243, 199), (251, 191, 36), (234, 88, 12), (124, 45, 18)]
    )
    clamped = max(0.0, min(1.0, ratio))
    scaled = clamped * (len(stops) - 1)
    idx = min(len(stops) - 2, int(math.floor(scaled)))
    return lerp_color(stops[idx], stops[idx + 1], scaled - idx)


# =============================================================================
# 2. 瀏覽器 Pyodide 視覺化控制器（DOM 綁定 + Canvas 繪圖 + 動畫）
# =============================================================================


class BrowserVisualizerApp:
    """在 Pyodide 內驅動整個網頁介面的 Python 視覺化應用程式。"""

    def __init__(self) -> None:
        from js import document, window
        from pyodide.ffi import create_proxy, to_js

        self.document = document
        self.window = window
        self.create_proxy = create_proxy
        self.to_js = to_js

        self.map_data: Optional[MapData] = None
        self.bfs: AlgoResult = AlgoResult(name="BFS")
        self.dfs: AlgoResult = AlgoResult(name="DFS")
        self.data_source_label: str = "尚未載入"
        self.view_mode: str = "path"  # "path" | "diff" | "heatmap"
        self.current_step: int = 999999
        self.play_timer: Any = None
        self.raw_bfs_buf: str = ""
        self.raw_dfs_buf: str = ""
        self._proxies: List[Any] = []

    def _keep_proxy(self, fn: Any) -> Any:
        proxy = self.create_proxy(fn)
        self._proxies.append(proxy)
        return proxy

    def _el(self, elem_id: str) -> Any:
        return self.document.getElementById(elem_id)

    def _length_mode(self) -> str:
        sel = self._el("lengthModeSel")
        return str(sel.value) if sel else "steps"

    def _unit(self) -> str:
        return "步" if self._length_mode() == "steps" else "格"

    def _max_steps(self) -> int:
        return max(len(self.bfs.visited), len(self.dfs.visited), 1)

    def _draw_round_rect(
        self,
        ctx: Any,
        x: float,
        y: float,
        w: float,
        h: float,
        radii: Any,
    ) -> None:
        ctx.beginPath()
        if hasattr(ctx, "roundRect"):
            if isinstance(radii, (list, tuple)):
                ctx.roundRect(x, y, w, h, self.to_js(list(radii)))
            else:
                ctx.roundRect(x, y, w, h, radii)
        else:
            r = radii[0] if isinstance(radii, (list, tuple)) else radii
            r = min(r, w / 2, h / 2)
            ctx.moveTo(x + r, y)
            ctx.arcTo(x + w, y, x + w, y + h, r)
            ctx.arcTo(x + w, y + h, x, y + h, r)
            ctx.arcTo(x, y + h, x, y, r)
            ctx.arcTo(x, y, x + w, y, r)
            ctx.closePath()

    # ---- 初始化與事件綁定 ----

    def mount(self) -> None:
        self._bind_events()
        self._update_python_runtime_badge()

        # 若有預先注入的 window.BFS_DFS_REPORT_DATA（例如 run_all.ps1 產出），優先載入
        injected = getattr(self.window, "BFS_DFS_REPORT_DATA", None)
        if injected is not None:
            try:
                py_obj = injected.to_py()
                self._load_from_report_dict(py_obj, source="output/report_data.js")
                return
            except Exception:
                pass

        self.render_all()

    async def auto_load_demo(self) -> None:
        """立即載入內建寫死的本組正式 13x13 迷宮與 C 語言 BFS/DFS 搜尋結果。"""
        if self.map_data is not None:
            return
        self.load_hardcoded_data()

    def load_hardcoded_data(self, _event: Any = None) -> None:
        self.stop_play()
        self.map_data = parse_map_txt(HARDCODED_MAP_TXT)
        self.bfs, self.dfs = parse_result_txt(HARDCODED_RESULT_TXT)
        self._el("mapText").value = HARDCODED_MAP_TXT.strip()
        self._el("resText").value = HARDCODED_RESULT_TXT.strip()
        self.data_source_label = "本組正式資料（13×13 迷宮＋C 語言 BFS/DFS 輸出，已內建寫死）"
        self.current_step = self._max_steps()
        self.render_all()

    def _load_from_report_dict(self, obj: Dict[str, Any], source: str) -> None:
        grid = obj.get("grid") or []
        if not grid:
            return
        start = tuple(obj["start"]) if obj.get("start") else None
        end = tuple(obj["end"]) if obj.get("end") else None
        self.map_data = MapData(
            rows=int(obj.get("rows", len(grid))),
            cols=int(obj.get("cols", len(grid[0]))),
            grid=[[int(v) for v in row] for row in grid],
            start=start,
            end=end,
        )
        b = obj.get("bfs") or {}
        d = obj.get("dfs") or {}
        self.bfs = AlgoResult(
            name="BFS",
            visited=[tuple(p) for p in b.get("visited", [])],
            path=[tuple(p) for p in b.get("path", [])],
            visited_count=b.get("visitedCount", b.get("visited_count")),
            path_length=b.get("pathLength", b.get("path_length")),
        )
        self.dfs = AlgoResult(
            name="DFS",
            visited=[tuple(p) for p in d.get("visited", [])],
            path=[tuple(p) for p in d.get("path", [])],
            visited_count=d.get("visitedCount", d.get("visited_count")),
            path_length=d.get("pathLength", d.get("path_length")),
        )
        self.data_source_label = source
        self.current_step = self._max_steps()
        self.render_all()

    def _update_python_runtime_badge(self) -> None:
        py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        badge = self._el("pyRuntimeBadge")
        if badge:
            badge.className = "py-badge ready"
            badge.textContent = f"🐍 Python {py_ver} (Pyodide WASM) 執行中"

        overlay = self._el("pyLoadingBanner")
        if overlay:
            overlay.style.display = "none"

        info = self._el("pyEngineInfo")
        if info:
            info.textContent = (
                f"直譯器：CPython {sys.version.splitlines()[0]}\n"
                f"執行環境：Pyodide WebAssembly（瀏覽器本機執行，無需後端伺服器）\n"
                f"核心模組：web_visualizer.py（負責 .txt 解析、Level 2 迷宮檢核、路線差異分析、Canvas 繪圖與動畫）"
            )

    def _bind_events(self) -> None:
        def on_click(elem_id: str, fn: Any) -> None:
            el = self._el(elem_id)
            if el:
                el.addEventListener("click", self._keep_proxy(fn))

        on_click("downloadMainBtn", lambda _e: self.download_main_canvas())
        on_click("downloadBarBtn", lambda _e: self.download_canvas("barCanvas", "03_metrics_comparison.png"))
        on_click("loadDemoBtn", lambda _e: self.load_hardcoded_data())
        on_click("runPySolverBtn", lambda _e: self.run_python_preview_solver())
        on_click("modePathBtn", lambda _e: self.set_view_mode("path"))
        on_click("modeDiffBtn", lambda _e: self.set_view_mode("diff"))
        on_click("modeHeatBtn", lambda _e: self.set_view_mode("heatmap"))
        on_click("applyPasteBtn", lambda _e: self.apply_pasted_text())
        on_click("playBtn", lambda _e: self.toggle_play())
        on_click("animEndBtn", lambda _e: self.reset_anim(True))
        on_click("animStartBtn", lambda _e: self.reset_anim(False))

        length_sel = self._el("lengthModeSel")
        if length_sel:
            length_sel.addEventListener("change", self._keep_proxy(lambda _e: self.render_all()))

        slider = self._el("stepSlider")
        if slider:
            slider.addEventListener(
                "input",
                self._keep_proxy(lambda e: self.on_slider_change(int(e.target.value))),
            )

        self._bind_file_input("mapFileInput", self._on_map_file_loaded)
        self._bind_file_input("resFileInput", self._on_result_file_loaded)
        self._bind_file_input("bfsFileInput", self._on_bfs_file_loaded)
        self._bind_file_input("dfsFileInput", self._on_dfs_file_loaded)

    def _bind_file_input(self, input_id: str, handler: Any) -> None:
        from js import FileReader

        el = self._el(input_id)
        if not el:
            return

        def on_change(event: Any) -> None:
            files = event.target.files
            if not files or files.length == 0:
                return
            file_obj = files.item(0)
            reader = FileReader.new()

            def on_load(_ev: Any) -> None:
                try:
                    self.stop_play()
                    handler(str(reader.result), str(file_obj.name))
                except Exception as exc:
                    self.window.alert(f"Python 解析檔案失敗：{exc}")

            reader.onload = self._keep_proxy(on_load)
            reader.readAsText(file_obj, "utf-8")
            event.target.value = ""

        el.addEventListener("change", self._keep_proxy(on_change))

    def _on_map_file_loaded(self, text: str, filename: str) -> None:
        self._el("mapText").value = text
        self.map_data = parse_map_txt(text)
        self.data_source_label = f"已載入地圖 {filename}"
        self.current_step = self._max_steps()
        self.render_all()

    def _on_result_file_loaded(self, text: str, filename: str) -> None:
        self._el("resText").value = text
        self.bfs, self.dfs = parse_result_txt(text)
        self.data_source_label = f"已載入 C 結果檔 {filename}"
        self.current_step = self._max_steps()
        self.render_all()

    def _on_bfs_file_loaded(self, text: str, filename: str) -> None:
        self.bfs = parse_single_algo_txt(text, "BFS")
        self.raw_bfs_buf = text
        self._el("resText").value = (
            f"[BFS]\n{self.raw_bfs_buf}\n[DFS]\n{self.raw_dfs_buf}"
            if self.raw_dfs_buf
            else f"[BFS]\n{self.raw_bfs_buf}"
        )
        self.data_source_label = f"已載入分檔結果 ({filename})"
        self.current_step = self._max_steps()
        self.render_all()

    def _on_dfs_file_loaded(self, text: str, filename: str) -> None:
        self.dfs = parse_single_algo_txt(text, "DFS")
        self.raw_dfs_buf = text
        self._el("resText").value = (
            f"[BFS]\n{self.raw_bfs_buf}\n[DFS]\n{self.raw_dfs_buf}"
            if self.raw_bfs_buf
            else f"[DFS]\n{self.raw_dfs_buf}"
        )
        self.data_source_label = f"已載入分檔結果 ({filename})"
        self.current_step = self._max_steps()
        self.render_all()

    def apply_pasted_text(self) -> None:
        try:
            self.stop_play()
            m_txt = str(self._el("mapText").value).strip()
            r_txt = str(self._el("resText").value).strip()
            if m_txt:
                self.map_data = parse_map_txt(m_txt)
            if r_txt:
                self.bfs, self.dfs = parse_result_txt(r_txt)
            self.data_source_label = "手動貼上內容"
            self.current_step = self._max_steps()
            self.render_all()
        except Exception as exc:
            self.window.alert(f"Python 解析 .txt 時發生錯誤：{exc}")

    def run_python_preview_solver(self) -> None:
        if self.map_data is None:
            self.window.alert("請先載入地圖（map.txt）或點「載入內建範例」！")
            return
        try:
            self.stop_play()
            self.bfs, self.dfs = solve_bfs_dfs_python(self.map_data)
            self._el("resText").value = format_result_txt(self.bfs, self.dfs).strip()
            self.data_source_label = "Python 內建演算法即時試算（預覽模式）"
            self.current_step = self._max_steps()
            self.render_all()
        except Exception as exc:
            self.window.alert(f"Python 試算失敗：{exc}")

    # ---- 模式切換與動畫控制 ----

    def set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        for btn_id, target in (
            ("modePathBtn", "path"),
            ("modeDiffBtn", "diff"),
            ("modeHeatBtn", "heatmap"),
        ):
            el = self._el(btn_id)
            if el:
                el.classList.toggle("active", mode == target)
        self.render_main_canvas()

    def stop_play(self) -> None:
        from js import clearInterval

        if self.play_timer is not None:
            clearInterval(self.play_timer)
            self.play_timer = None
            btn = self._el("playBtn")
            if btn:
                btn.textContent = "▶ 播放同步走訪動畫"

    def toggle_play(self) -> None:
        from js import setInterval

        if self.map_data is None:
            return
        if self.play_timer is not None:
            self.stop_play()
            return

        max_steps = self._max_steps()
        if self.current_step >= max_steps:
            self.current_step = 0

        self._el("playBtn").textContent = "⏸ 暫停動畫"
        speed = int(self._el("speedSel").value)

        def tick() -> None:
            self.current_step += 1
            if self.current_step >= max_steps:
                self.current_step = max_steps
                self.stop_play()
            self._el("stepSlider").value = str(self.current_step)
            self._el("stepLabel").textContent = f"{self.current_step} / {max_steps}"
            self.render_main_canvas()

        self.play_timer = setInterval(self._keep_proxy(tick), speed)

    def reset_anim(self, to_end: bool) -> None:
        self.stop_play()
        max_steps = self._max_steps() if self.map_data is not None else 0
        self.current_step = max_steps if to_end else 0
        self._el("stepSlider").value = str(self.current_step)
        self._el("stepLabel").textContent = f"{self.current_step} / {max_steps}"
        self.render_main_canvas()

    def on_slider_change(self, val: int) -> None:
        self.stop_play()
        self.current_step = val
        max_steps = self._max_steps() if self.map_data is not None else 0
        self._el("stepLabel").textContent = f"{self.current_step} / {max_steps}"
        self.render_main_canvas()

    def download_main_canvas(self) -> None:
        names = {
            "path": "01_paths_side_by_side.png",
            "diff": "02_route_diff_overlay.png",
            "heatmap": "02_traversal_heatmap.png",
        }
        self.download_canvas("mainCanvas", names.get(self.view_mode, "01_paths_side_by_side.png"))

    def download_canvas(self, canvas_id: str, filename: str) -> None:
        canvas = self._el(canvas_id)
        if not canvas:
            return
        link = self.document.createElement("a")
        link.download = filename
        link.href = canvas.toDataURL("image/png")
        link.click()

    # ---- 狀態列、Level 2 檢核與摘要渲染 ----

    def update_status_badges(self) -> None:
        has_map = self.map_data is not None and len(self.map_data.grid) > 0
        has_bfs = bool(self.bfs.visited or self.bfs.path)
        has_dfs = bool(self.dfs.visited or self.dfs.path)

        def set_badge(elem_id: str, ok: bool, ok_txt: str, wait_txt: str) -> None:
            el = self._el(elem_id)
            if not el:
                return
            el.className = "badge " + ("badge-ok" if ok else "badge-warn")
            el.textContent = ok_txt if ok else wait_txt

        set_badge(
            "statusMap",
            has_map,
            f"地圖：{self.map_data.rows}×{self.map_data.cols} ✓" if has_map else "",
            "地圖 map.txt：尚未載入",
        )
        set_badge(
            "statusBfs",
            has_bfs,
            f"BFS 結果：已載入 ({self.bfs.get_visited_count()} 格) ✓",
            "BFS 結果：尚未載入",
        )
        set_badge(
            "statusDfs",
            has_dfs,
            f"DFS 結果：已載入 ({self.dfs.get_visited_count()} 格) ✓",
            "DFS 結果：尚未載入",
        )
        src_el = self._el("statusSource")
        if src_el:
            src_el.textContent = f"資料來源：{self.data_source_label}"

    def render_level2_validation(self) -> None:
        box = self._el("level2CheckRow")
        if not box:
            return
        if self.map_data is None:
            box.innerHTML = ""
            return

        val = validate_level2_maze(self.map_data)
        items = [
            (
                len(val.branch_points) >= 2,
                f"分岔點：{len(val.branch_points)} 個（標準 ≥ 2）",
            ),
            (
                val.cycle_count >= 1,
                f"簡單環：{val.cycle_count} 個獨立環（標準 ≥ 1）",
            ),
            (
                val.has_two_paths,
                "S→E 至少 2 種走法：" + ("符合" if val.has_two_paths else "不足"),
            ),
            (
                val.has_start and val.has_end,
                f"起終點標示：S={self.map_data.start} / E={self.map_data.end}",
            ),
        ]
        summary_cls = "badge-ok" if val.is_level2_valid else "badge-warn"
        summary_txt = (
            "Level 2 迷宮規格檢核：全部通過 ✓"
            if val.is_level2_valid
            else "Level 2 迷宮規格檢核：部分條件未達標"
        )
        html_parts = [f'<span class="badge {summary_cls}">{summary_txt}</span>']
        for ok, label in items:
            cls = "badge-ok" if ok else "badge-warn"
            mark = "✓" if ok else "✗"
            html_parts.append(f'<span class="badge {cls}">{mark} {label}</span>')
        box.innerHTML = " ".join(html_parts)

    def render_summary(self) -> None:
        if self.map_data is None:
            return
        mode = self._length_mode()
        unit = self._unit()
        bfs_ok = self.bfs.has_valid_path()
        dfs_ok = self.dfs.has_valid_path()
        diff_stats = analyze_path_diff(self.bfs, self.dfs, mode)

        bfs_len_txt = f"{diff_stats.bfs_len} {unit}" if bfs_ok else "無路徑"
        dfs_len_txt = f"{diff_stats.dfs_len} {unit}" if dfs_ok else "無路徑"

        if bfs_ok and dfs_ok:
            delta = diff_stats.dfs_len - diff_stats.bfs_len
            if delta > 0:
                diff_txt = f"比 BFS 多繞了 {delta} {unit}"
            elif delta == 0:
                diff_txt = "與 BFS 等長"
            else:
                diff_txt = f"比 BFS 短 {-delta} {unit}"
        else:
            diff_txt = "尚未完整載入兩者路徑"

        self._el("statsRow").innerHTML = f"""
          <div class="stat-box bfs">
            <div class="stat-label">BFS 路徑長度（{"保證最短" if bfs_ok else "無路徑 / 尚未載入"}）</div>
            <div class="stat-val" style="color:var(--bfs);">{bfs_len_txt}</div>
          </div>
          <div class="stat-box bfs">
            <div class="stat-label">BFS 走訪格數</div>
            <div class="stat-val" style="color:var(--bfs);">{diff_stats.bfs_visited} 格</div>
          </div>
          <div class="stat-box dfs">
            <div class="stat-label">DFS 路徑長度（{diff_txt}）</div>
            <div class="stat-val" style="color:var(--dfs);">{dfs_len_txt}</div>
          </div>
          <div class="stat-box dfs">
            <div class="stat-label">DFS 走訪格數</div>
            <div class="stat-val" style="color:var(--dfs);">{diff_stats.dfs_visited} 格</div>
          </div>
          <div class="stat-box diff">
            <div class="stat-label">路線重疊 / 差異格數</div>
            <div class="stat-val" style="color:#7c3aed;font-size:18px;">
              重疊 {len(diff_stats.shared_cells)} 格 ｜ 僅BFS {len(diff_stats.bfs_only_cells)} ｜ 僅DFS {len(diff_stats.dfs_only_cells)}
            </div>
          </div>
        """

        self._el("tblBfsStats").innerHTML = (
            f"路徑長度：<strong>{bfs_len_txt}</strong> ／ 走訪格數：<strong>{diff_stats.bfs_visited} 格</strong>"
        )
        self._el("tblDfsStats").innerHTML = (
            f"路徑長度：<strong>{dfs_len_txt}</strong> ／ 走訪格數：<strong>{diff_stats.dfs_visited} 格</strong>"
        )

        max_steps = self._max_steps()
        slider = self._el("stepSlider")
        slider.max = str(max_steps)
        if self.current_step > max_steps:
            self.current_step = max_steps
        slider.value = str(self.current_step)
        self._el("stepLabel").textContent = f"{self.current_step} / {max_steps}"

    # ---- Canvas 繪圖（全由 Python 控制 2D Context） ----

    def draw_empty_canvas(self, canvas_id: str, main_msg: str, sub_msg: str) -> None:
        canvas = self._el(canvas_id)
        ctx = canvas.getContext("2d")
        w, h = canvas.width, canvas.height
        ctx.fillStyle = "#f8fafc"
        ctx.fillRect(0, 0, w, h)
        ctx.save()
        ctx.strokeStyle = "#cbd5e1"
        ctx.lineWidth = 3
        ctx.setLineDash(self.to_js([12, 8]))
        ctx.strokeRect(28, 28, w - 56, h - 56)
        ctx.restore()
        ctx.fillStyle = "#334155"
        ctx.font = "bold 28px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "middle"
        ctx.fillText(main_msg, w / 2, h / 2 - 22)
        ctx.fillStyle = "#64748b"
        ctx.font = "19px 'Microsoft JhengHei', sans-serif"
        ctx.fillText(sub_msg, w / 2, h / 2 + 24)

    def _draw_start_end_badges(
        self,
        ctx: Any,
        ox: float,
        oy: float,
        cell: int,
        start: Optional[Point],
        end: Optional[Point],
    ) -> None:
        def draw_badge(pt: Optional[Point], label: str, bg: str) -> None:
            if not pt:
                return
            px = ox + (pt[1] + 0.5) * cell
            py = oy + (pt[0] + 0.5) * cell
            ctx.beginPath()
            ctx.arc(px, py, cell * 0.38, 0, math.pi * 2)
            ctx.fillStyle = bg
            ctx.fill()
            ctx.strokeStyle = "#ffffff"
            ctx.lineWidth = 2.2
            ctx.stroke()
            ctx.fillStyle = "#ffffff"
            ctx.font = f"bold {max(12, int(cell * 0.45))}px sans-serif"
            ctx.textAlign = "center"
            ctx.textBaseline = "middle"
            ctx.fillText(label, px, py + 1)

        draw_badge(start, "S", "#10b981")
        draw_badge(end, "E", "#ef4444")

    def _draw_maze_panel(
        self,
        ctx: Any,
        x0: float,
        y0: float,
        box_w: float,
        box_h: float,
        algo: AlgoResult,
        cfg: Dict[str, str],
    ) -> None:
        assert self.map_data is not None
        rows, cols, grid = self.map_data.rows, self.map_data.cols, self.map_data.grid
        start, end = self.map_data.start, self.map_data.end

        cell = max(4, int(min(box_w / cols, box_h / rows)))
        draw_w = cell * cols
        draw_h = cell * rows
        ox = x0 + int((box_w - draw_w) / 2)
        oy = y0 + int((box_h - draw_h) / 2)

        # 子標題
        ctx.fillStyle = "#0f172a"
        ctx.font = "bold 24px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "alphabetic"
        ctx.fillText(cfg["title"], ox + draw_w / 2, oy - 20)

        max_steps = self._max_steps()
        show_final = self.current_step >= max_steps
        shown_visited = algo.visited[: min(self.current_step, len(algo.visited))]
        visit_map: Dict[Point, int] = {pt: i + 1 for i, pt in enumerate(shown_visited)}
        path_set: Set[Point] = set(algo.path) if show_final else set()
        show_nums = self.view_mode == "heatmap" and max(rows, cols) <= 18

        for r in range(rows):
            for c in range(cols):
                cx = ox + c * cell
                cy = oy + r * cell
                pt = (r, c)
                if grid[r][c] == 1:
                    ctx.fillStyle = "#1e293b"
                elif pt in visit_map:
                    if self.view_mode == "heatmap":
                        step_idx = visit_map[pt]
                        ctx.fillStyle = heat_color(
                            cfg["type"],
                            step_idx / max(1, len(algo.visited)),
                        )
                    else:
                        ctx.fillStyle = cfg["pathCell"] if pt in path_set else cfg["visitedBg"]
                else:
                    ctx.fillStyle = "#f8fafc"

                ctx.fillRect(cx, cy, cell, cell)
                ctx.strokeStyle = "#cbd5e1"
                ctx.lineWidth = 0.8
                ctx.strokeRect(cx, cy, cell, cell)

                if show_nums and pt in visit_map and pt != start and pt != end:
                    step_idx = visit_map[pt]
                    ctx.fillStyle = "#ffffff" if step_idx > len(algo.visited) * 0.5 else "#0f172a"
                    ctx.font = f"bold {max(10, int(cell * 0.34))}px Consolas, monospace"
                    ctx.textAlign = "center"
                    ctx.textBaseline = "middle"
                    ctx.fillText(str(step_idx), cx + cell / 2, cy + cell / 2)

        # 繪製最終路徑折線或當前探索前沿點
        if show_final and len(algo.path) >= 2:
            ctx.save()
            ctx.beginPath()
            for i, (r, c) in enumerate(algo.path):
                px = ox + (c + 0.5) * cell
                py = oy + (r + 0.5) * cell
                if i == 0:
                    ctx.moveTo(px, py)
                else:
                    ctx.lineTo(px, py)
            if self.view_mode == "heatmap":
                ctx.strokeStyle = "#ffffff"
                ctx.lineWidth = max(5, cell * 0.22)
                ctx.lineCap = "round"
                ctx.lineJoin = "round"
                ctx.stroke()
                ctx.setLineDash(self.to_js([8, 6]))
                ctx.strokeStyle = "#0f172a"
                ctx.lineWidth = max(2.5, cell * 0.11)
                ctx.stroke()
            else:
                ctx.strokeStyle = cfg["pathLine"]
                ctx.lineWidth = max(3.5, cell * 0.16)
                ctx.lineCap = "round"
                ctx.lineJoin = "round"
                ctx.stroke()
            ctx.restore()
        elif not show_final and shown_visited:
            cr, cc = shown_visited[-1]
            ctx.beginPath()
            ctx.arc(ox + (cc + 0.5) * cell, oy + (cr + 0.5) * cell, cell * 0.34, 0, math.pi * 2)
            ctx.fillStyle = cfg["pathLine"]
            ctx.fill()
            ctx.strokeStyle = "#ffffff"
            ctx.lineWidth = 2
            ctx.stroke()

        self._draw_start_end_badges(ctx, ox, oy, cell, start, end)

        ctx.strokeStyle = "#334155"
        ctx.lineWidth = 2.2
        ctx.strokeRect(ox, oy, draw_w, draw_h)

        # 下方數據標籤盒
        unit = self._unit()
        has_p = algo.has_valid_path()
        plen = algo.get_path_length(self._length_mode())
        len_str = f"{plen} {unit}" if has_p else "無路徑"
        vcnt = algo.get_visited_count() if show_final else len(shown_visited)
        box_text = f"路徑長度：{len_str}   ｜   走訪格數：{vcnt} 格   ｜   {cfg['badge']}"

        pill_y = oy + draw_h + 18
        pill_w = min(draw_w + 40, box_w - 10)
        pill_x = ox + draw_w / 2 - pill_w / 2

        ctx.fillStyle = cfg["pillBg"]
        ctx.strokeStyle = cfg["pathLine"]
        ctx.lineWidth = 1.6
        self._draw_round_rect(ctx, pill_x, pill_y, pill_w, 42, 10)
        ctx.fill()
        ctx.stroke()

        ctx.fillStyle = cfg["pillFg"]
        ctx.font = "bold 17px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "middle"
        ctx.fillText(box_text, ox + draw_w / 2, pill_y + 21)

    def _render_diff_overlay(self, ctx: Any, w: int, h: int) -> None:
        """路線差異疊圖模式：在同一迷宮中清楚顯示 BFS vs DFS 路線差異。"""
        assert self.map_data is not None
        rows, cols, grid = self.map_data.rows, self.map_data.cols, self.map_data.grid
        start, end = self.map_data.start, self.map_data.end
        diff = analyze_path_diff(self.bfs, self.dfs, self._length_mode())
        unit = self._unit()

        ctx.fillStyle = "#0f172a"
        ctx.font = "bold 28px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "alphabetic"
        ctx.fillText(
            f"BFS 與 DFS 路線差異疊圖比較（地圖大小：{rows} × {cols}）",
            w / 2,
            46,
        )

        # 左側大迷宮，右側差異分析面板
        box_x, box_y, box_w, box_h = 60, 86, 900, 660
        cell = max(4, int(min(box_w / cols, box_h / rows)))
        draw_w = cell * cols
        draw_h = cell * rows
        ox = box_x + int((box_w - draw_w) / 2)
        oy = box_y + int((box_h - draw_h) / 2)

        bfs_vis_set = set(self.bfs.visited)
        dfs_vis_set = set(self.dfs.visited)

        for r in range(rows):
            for c in range(cols):
                cx = ox + c * cell
                cy = oy + r * cell
                pt = (r, c)
                if grid[r][c] == 1:
                    ctx.fillStyle = "#1e293b"
                elif pt in diff.shared_cells:
                    ctx.fillStyle = "#ddd6fe"  # 兩者共同路線：淡紫
                elif pt in diff.bfs_only_cells:
                    ctx.fillStyle = "#bae6fd"  # 僅 BFS 路線：淡藍
                elif pt in diff.dfs_only_cells:
                    ctx.fillStyle = "#fed7aa"  # 僅 DFS 路線：淡橘
                elif pt in bfs_vis_set or pt in dfs_vis_set:
                    ctx.fillStyle = "#f1f5f9"  # 僅探索過但非最終路線
                else:
                    ctx.fillStyle = "#ffffff"

                ctx.fillRect(cx, cy, cell, cell)
                ctx.strokeStyle = "#cbd5e1"
                ctx.lineWidth = 0.8
                ctx.strokeRect(cx, cy, cell, cell)

        # 先畫 DFS 橘色虛線（偏移 +2px 避免與 BFS 完全蓋住）
        if len(self.dfs.path) >= 2:
            ctx.save()
            ctx.beginPath()
            offset = max(2.0, cell * 0.08)
            for i, (r, c) in enumerate(self.dfs.path):
                px = ox + (c + 0.5) * cell + offset
                py = oy + (r + 0.5) * cell + offset
                if i == 0:
                    ctx.moveTo(px, py)
                else:
                    ctx.lineTo(px, py)
            ctx.strokeStyle = "#ea580c"
            ctx.lineWidth = max(3.5, cell * 0.14)
            ctx.lineCap = "round"
            ctx.lineJoin = "round"
            ctx.setLineDash(self.to_js([10, 7]))
            ctx.stroke()
            ctx.restore()

        # 再畫 BFS 藍色實線（偏移 -2px）
        if len(self.bfs.path) >= 2:
            ctx.save()
            ctx.beginPath()
            offset = -max(2.0, cell * 0.08)
            for i, (r, c) in enumerate(self.bfs.path):
                px = ox + (c + 0.5) * cell + offset
                py = oy + (r + 0.5) * cell + offset
                if i == 0:
                    ctx.moveTo(px, py)
                else:
                    ctx.lineTo(px, py)
            ctx.strokeStyle = "#0284c7"
            ctx.lineWidth = max(4.0, cell * 0.16)
            ctx.lineCap = "round"
            ctx.lineJoin = "round"
            ctx.stroke()
            ctx.restore()

        self._draw_start_end_badges(ctx, ox, oy, cell, start, end)
        ctx.strokeStyle = "#334155"
        ctx.lineWidth = 2.4
        ctx.strokeRect(ox, oy, draw_w, draw_h)

        # 右側分析卡片
        px0, py0, pw = 1000, 108, 540
        ctx.fillStyle = "#f8fafc"
        ctx.strokeStyle = "#cbd5e1"
        ctx.lineWidth = 1.6
        self._draw_round_rect(ctx, px0, py0, pw, 620, 14)
        ctx.fill()
        ctx.stroke()

        ctx.fillStyle = "#0f172a"
        ctx.font = "bold 22px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "left"
        ctx.textBaseline = "middle"
        ctx.fillText("路線差異分析摘要（Python 計算）", px0 + 26, py0 + 42)

        delta = diff.dfs_len - diff.bfs_len
        delta_txt = (
            f"DFS 比 BFS 多繞 {delta} {unit}"
            if delta > 0
            else ("兩者路徑等長" if delta == 0 else f"DFS 比 BFS 短 {-delta} {unit}")
        )
        rows_info = [
            ("#0284c7", "#e0f2fe", "BFS 最短路徑（藍色實線）", f"{diff.bfs_len} {unit} ｜ 走訪 {diff.bfs_visited} 格"),
            ("#ea580c", "#ffedd5", "DFS 搜尋路徑（橘色虛線）", f"{diff.dfs_len} {unit} ｜ 走訪 {diff.dfs_visited} 格"),
            ("#7c3aed", "#ede9fe", "兩者重疊路段（紫色底）", f"共同經過 {len(diff.shared_cells)} 格"),
            ("#0369a1", "#f0f9ff", "僅 BFS 經過（淺藍底）", f"獨有 {len(diff.bfs_only_cells)} 格"),
            ("#c2410c", "#fff7ed", "僅 DFS 經過（淺橘底）", f"獨有 {len(diff.dfs_only_cells)} 格"),
            ("#0f172a", "#e2e8f0", "長度差異結論", delta_txt),
        ]

        cy_card = py0 + 82
        for stroke_col, bg_col, title_txt, val_txt in rows_info:
            ctx.fillStyle = bg_col
            ctx.strokeStyle = stroke_col
            ctx.lineWidth = 1.5
            self._draw_round_rect(ctx, px0 + 24, cy_card, pw - 48, 74, 10)
            ctx.fill()
            ctx.stroke()

            ctx.fillStyle = "#334155"
            ctx.font = "bold 15px 'Microsoft JhengHei', sans-serif"
            ctx.fillText(title_txt, px0 + 42, cy_card + 24)

            ctx.fillStyle = stroke_col
            ctx.font = "bold 20px 'Microsoft JhengHei', sans-serif"
            ctx.fillText(val_txt, px0 + 42, cy_card + 52)
            cy_card += 86

    def render_main_canvas(self) -> None:
        if self.map_data is None:
            return
        canvas = self._el("mainCanvas")
        ctx = canvas.getContext("2d")
        w, h = canvas.width, canvas.height

        ctx.fillStyle = "#ffffff"
        ctx.fillRect(0, 0, w, h)

        if self.view_mode == "diff":
            self._render_diff_overlay(ctx, w, h)
            return

        title = (
            f"BFS 與 DFS 走訪順序熱力圖（地圖大小：{self.map_data.rows} × {self.map_data.cols}，色越深越晚走訪）"
            if self.view_mode == "heatmap"
            else f"BFS 與 DFS 迷宮路徑搜尋結果並排比較（地圖大小：{self.map_data.rows} × {self.map_data.cols}）"
        )
        ctx.fillStyle = "#0f172a"
        ctx.font = "bold 28px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "alphabetic"
        ctx.fillText(title, w / 2, 46)

        mode = self._length_mode()
        bfs_ok = self.bfs.has_valid_path()
        dfs_ok = self.dfs.has_valid_path()
        bfs_len = self.bfs.get_path_length(mode)
        dfs_len = self.dfs.get_path_length(mode)

        bfs_badge = "保證最短路徑 ✓" if bfs_ok else "無路徑 / 尚未載入"
        if not dfs_ok:
            dfs_badge = "無路徑 / 尚未載入"
        elif not bfs_ok:
            dfs_badge = "已找到路徑"
        elif dfs_len > bfs_len:
            dfs_badge = "不保證最短路徑"
        else:
            dfs_badge = "此例與最短相同"

        self._draw_maze_panel(
            ctx,
            40,
            96,
            730,
            585,
            self.bfs,
            {
                "type": "bfs",
                "title": "BFS 廣度優先搜尋（佇列 Queue）",
                "visitedBg": "#bae6fd",
                "pathCell": "#7dd3fc",
                "pathLine": "#0284c7",
                "pillBg": "#f0f9ff",
                "pillFg": "#0369a1",
                "badge": bfs_badge,
            },
        )
        self._draw_maze_panel(
            ctx,
            830,
            96,
            730,
            585,
            self.dfs,
            {
                "type": "dfs",
                "title": "DFS 深度優先搜尋（堆疊 Stack）",
                "visitedBg": "#fed7aa",
                "pathCell": "#fdba74",
                "pathLine": "#ea580c",
                "pillBg": "#fff7ed",
                "pillFg": "#c2410c",
                "badge": dfs_badge,
            },
        )

        # 底部圖例
        legend_y = h - 36
        items = [
            ("#1e293b", "#1e293b", "牆壁"),
            ("#f8fafc", "#94a3b8", "未走訪通路"),
            ("#bae6fd", "#0284c7", "BFS 走訪區"),
            ("#fed7aa", "#ea580c", "DFS 走訪區"),
            ("#10b981", "#10b981", "起點 (S)"),
            ("#ef4444", "#ef4444", "終點 (E)"),
        ]
        lx = 260
        ctx.font = "bold 16px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "left"
        ctx.textBaseline = "middle"
        for fill_col, border_col, label in items:
            ctx.fillStyle = fill_col
            ctx.fillRect(lx, legend_y - 10, 20, 20)
            ctx.strokeStyle = border_col
            ctx.lineWidth = 1.5
            ctx.strokeRect(lx, legend_y - 10, 20, 20)
            ctx.fillStyle = "#334155"
            ctx.fillText(label, lx + 28, legend_y)
            lx += 180

    def render_bar_canvas(self) -> None:
        if self.map_data is None:
            return
        canvas = self._el("barCanvas")
        ctx = canvas.getContext("2d")
        w, h = canvas.width, canvas.height
        unit = self._unit()
        mode = self._length_mode()
        bfs_len = self.bfs.get_path_length(mode)
        dfs_len = self.dfs.get_path_length(mode)
        bfs_vis = self.bfs.get_visited_count()
        dfs_vis = self.dfs.get_visited_count()

        ctx.fillStyle = "#ffffff"
        ctx.fillRect(0, 0, w, h)

        ctx.fillStyle = "#0f172a"
        ctx.font = "bold 25px 'Microsoft JhengHei', sans-serif"
        ctx.textAlign = "center"
        ctx.textBaseline = "alphabetic"
        ctx.fillText("BFS 與 DFS 實測數據對比（Python 視覺化輸出）", w / 2, 42)

        def draw_group(x0: float, title: str, v1: int, v2: int, u: str) -> None:
            gw, gh, gy = 520, 260, 110
            ctx.fillStyle = "#0f172a"
            ctx.font = "bold 20px 'Microsoft JhengHei', sans-serif"
            ctx.textAlign = "center"
            ctx.fillText(title, x0 + gw / 2, 86)

            max_v = max(v1, v2, 1) * 1.25
            ctx.strokeStyle = "#cbd5e1"
            ctx.lineWidth = 1.5
            ctx.beginPath()
            ctx.moveTo(x0 + 40, gy + gh)
            ctx.lineTo(x0 + gw - 40, gy + gh)
            ctx.stroke()

            bars = [
                ("BFS (廣度優先)", v1, "#0284c7", x0 + 125),
                ("DFS (深度優先)", v2, "#ea580c", x0 + 305),
            ]
            for label, val, color, bx in bars:
                bh = (val / max_v) * gh
                by = gy + gh - bh
                ctx.fillStyle = color
                self._draw_round_rect(ctx, bx, by, 105, bh, [8, 8, 0, 0])
                ctx.fill()

                ctx.fillStyle = "#0f172a"
                ctx.font = "bold 22px 'Microsoft JhengHei', sans-serif"
                ctx.fillText(f"{val} {u}", bx + 52.5, by - 12)

                ctx.fillStyle = "#334155"
                ctx.font = "bold 17px 'Microsoft JhengHei', sans-serif"
                ctx.fillText(label, bx + 52.5, gy + gh + 32)

        draw_group(70, f"找到的路徑長度（{unit}）", bfs_len, dfs_len, unit)
        draw_group(690, "總走訪格數（格）", bfs_vis, dfs_vis, "格")

    def render_all(self) -> None:
        self.update_status_badges()
        self.render_level2_validation()
        if self.map_data is None or not self.map_data.grid:
            self._el("statsRow").innerHTML = ""
            self._el("tblBfsStats").textContent = "尚未載入資料"
            self._el("tblDfsStats").textContent = "尚未載入資料"
            self._el("stepLabel").textContent = "-"
            self.draw_empty_canvas(
                "mainCanvas",
                "尚未載入地圖與搜尋結果",
                "請點上方「⚡ 載入內建範例」或載入 map.txt 與 result.txt",
            )
            self.draw_empty_canvas(
                "barCanvas",
                "載入資料後將由 Python 自動繪製量化對比長條圖",
                "會自動計算並比較 BFS 與 DFS 的路徑長度與走訪格數",
            )
            return

        self.render_summary()
        self.render_main_canvas()
        self.render_bar_canvas()


_APP_INSTANCE: Optional[BrowserVisualizerApp] = None


async def start_browser_app() -> BrowserVisualizerApp:
    """Pyodide 啟動入口函式，由 index.html 呼叫。"""
    global _APP_INSTANCE
    _APP_INSTANCE = BrowserVisualizerApp()
    _APP_INSTANCE.mount()
    await _APP_INSTANCE.auto_load_demo()
    return _APP_INSTANCE
