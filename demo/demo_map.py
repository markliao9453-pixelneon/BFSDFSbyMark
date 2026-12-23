#!/usr/bin/env python3
"""
範例 Python 地圖產生器（拿到隊友的 Python 地圖程式後可直接替換此檔）

輸出格式（標準空格分隔網格）：
  第 1 行：列數 欄數 (ROWS COLS)
  後續每行：地圖內容
    1 = 牆壁
    0 = 通路
    S = 起點
    E = 終點

用法：
  python demo/demo_map.py --out demo/sample_map.txt
"""

import argparse
from pathlib import Path

DEFAULT_MAZE = [
    "1 1 1 1 1 1 1 1 1 1 1 1 1 1 1",
    "1 S 0 0 0 0 0 1 0 0 0 0 0 0 1",
    "1 0 1 1 1 1 0 1 0 1 1 1 1 0 1",
    "1 0 0 0 0 1 0 0 0 1 0 0 0 0 1",
    "1 1 1 1 0 1 1 1 0 1 0 1 1 0 1",
    "1 0 0 0 0 0 0 0 0 0 0 1 0 0 1",
    "1 0 1 1 1 1 0 1 1 1 0 1 0 1 1",
    "1 0 0 0 0 1 0 0 0 1 0 0 0 0 1",
    "1 1 1 1 0 1 1 1 0 1 1 1 1 0 1",
    "1 0 0 0 0 0 0 1 0 0 0 0 0 0 1",
    "1 0 1 1 1 1 0 1 1 1 0 1 1 0 1",
    "1 0 0 0 0 1 0 0 0 0 0 1 0 0 1",
    "1 1 1 1 0 1 1 1 0 1 1 1 0 1 1",
    "1 0 0 0 0 0 0 0 0 0 0 0 0 E 1",
    "1 1 1 1 1 1 1 1 1 1 1 1 1 1 1",
]


def save_map(output_path: Path) -> None:
    rows = len(DEFAULT_MAZE)
    cols = len(DEFAULT_MAZE[0].split())
    lines = [f"{rows} {cols}"] + DEFAULT_MAZE
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[demo_map.py] 已產生 {rows}x{cols} 地圖至：{output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="產生範例迷宮地圖檔")
    parser.add_argument(
        "--out",
        default="demo/sample_map.txt",
        help="輸出地圖路徑（預設 demo/sample_map.txt）",
    )
    args = parser.parse_args()
    save_map(Path(args.out))


if __name__ == "__main__":
    main()
