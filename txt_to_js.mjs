#!/usr/bin/env node
/**
 * 輕量 .txt -> output/report_data.js 轉換器
 * 讓沒有安裝 Python 的 Windows 電腦也能直接把 map.txt + result.txt 餵給 visualizer.html 畫圖並匯出高解析 PNG。
 */

import fs from "node:fs";
import path from "node:path";

function parseArgs(argv) {
  const out = { lengthMode: "steps", out: "output/report_data.js" };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === "--map") out.map = argv[++i];
    else if (k === "--result") out.result = argv[++i];
    else if (k === "--bfs") out.bfs = argv[++i];
    else if (k === "--dfs") out.dfs = argv[++i];
    else if (k === "--out") out.out = argv[++i];
    else if (k === "--length-mode") out.lengthMode = argv[++i];
  }
  return out;
}

function tokenizeRow(line) {
  const s = line.trim();
  if (s.includes(",")) return s.split(",").map((t) => t.trim()).filter(Boolean);
  const parts = s.split(/\s+/);
  return parts.length > 1 ? parts : [...s];
}

function parseMap(raw) {
  const cleaned = raw.replace(/^\uFEFF/, "").trim();
  if (cleaned.startsWith("{")) {
    const obj = JSON.parse(cleaned);
    const grid = obj.grid.map((row) => row.map((v) => (v === 1 || v === "1" || v === "#" ? 1 : 0)));
    return { rows: grid.length, cols: grid[0].length, grid, start: obj.start, end: obj.end };
  }
  const lines = cleaned.split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("//"));
  let start = null;
  let end = null;
  let gridLines = [];

  for (const ln of lines) {
    const ms = ln.match(/^(?:START|起點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$/i);
    const me = ln.match(/^(?:END|GOAL|終點)\s*[:=]\s*\(?\s*(\d+)\s*[,\s]\s*(\d+)\s*\)?$/i);
    if (ms) { start = [Number(ms[1]), Number(ms[2])]; continue; }
    if (me) { end = [Number(me[1]), Number(me[2])]; continue; }
    gridLines.push(ln);
  }

  let expectedRows = null;
  if (gridLines.length) {
    const fp = gridLines[0].split(/\s+/);
    if (fp.length === 2 && fp.every((p) => /^\d+$/.test(p))) {
      expectedRows = Number(fp[0]);
      gridLines = gridLines.slice(1);
    }
  }
  if (gridLines.length) {
    const se = gridLines[0].split(/\s+/);
    if (se.length === 4 && se.every((p) => /^\d+$/.test(p)) && (expectedRows === null || gridLines.length - 1 === expectedRows)) {
      start = [Number(se[0]), Number(se[1])];
      end = [Number(se[2]), Number(se[3])];
      gridLines = gridLines.slice(1);
    }
  }

  const grid = gridLines.map((ln, r) =>
    tokenizeRow(ln).map((tok, c) => {
      const ch = tok[0];
      if (ch === "1" || ch === "#") return 1;
      if (ch === "S" || ch === "s" || ch === "2") { start = [r, c]; return 0; }
      if (ch === "E" || ch === "e" || ch === "G" || ch === "g" || ch === "3") { end = [r, c]; return 0; }
      return 0;
    })
  );

  return { rows: grid.length, cols: grid[0].length, grid, start, end };
}

function extractPoints(text) {
  const paren = [...text.matchAll(/\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)/g)];
  if (paren.length) return paren.map((m) => [Number(m[1]), Number(m[2])]);
  const comma = [...text.matchAll(/(-?\d+)\s*,\s*(-?\d+)/g)];
  if (comma.length) return comma.map((m) => [Number(m[1]), Number(m[2])]);
  const nums = [...text.matchAll(/-?\d+/g)].map((m) => Number(m[0]));
  const pts = [];
  for (let i = 0; i + 1 < nums.length; i += 2) pts.push([nums[i], nums[i + 1]]);
  return pts;
}

function parseResultText(raw) {
  const cleaned = raw.replace(/^\uFEFF/, "").trim();
  if (cleaned.startsWith("{")) {
    const obj = JSON.parse(cleaned);
    const b = obj.bfs || obj.BFS || {};
    const d = obj.dfs || obj.DFS || {};
    return {
      bfs: { visited: b.visited || [], path: b.path || [], visitedCount: b.visited_count ?? null, pathLength: b.path_length ?? null },
      dfs: { visited: d.visited || [], path: d.path || [], visitedCount: d.visited_count ?? null, pathLength: d.path_length ?? null },
    };
  }
  const res = {
    BFS: { visited: [], path: [], visitedCount: null, pathLength: null },
    DFS: { visited: [], path: [], visitedCount: null, pathLength: null },
  };
  let curAlgo = null;
  let curField = null;

  for (const rawLine of cleaned.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("//")) continue;
    const sec = line.match(/^[\[\=\-\s]*(BFS|DFS)[\]\=\-\s]*$/i);
    if (sec) { curAlgo = sec[1].toUpperCase(); curField = null; continue; }

    const kv = line.match(/^(?:(BFS|DFS)[_\s\-]*)?(VISITED_COUNT|PATH_LENGTH|VISITED|PATH)\s*[:=]\s*(.*)$/i);
    if (kv) {
      const a = (kv[1] || curAlgo || "").toUpperCase();
      const f = kv[2].toUpperCase();
      const v = kv[3].trim();
      if (res[a]) {
        curAlgo = a;
        curField = f;
        if (f === "VISITED") res[a].visited.push(...extractPoints(v));
        else if (f === "PATH") res[a].path.push(...extractPoints(v));
        else if (f === "VISITED_COUNT") { const m = v.match(/\d+/); if (m) res[a].visitedCount = Number(m[0]); }
        else if (f === "PATH_LENGTH") { const m = v.match(/\d+/); if (m) res[a].pathLength = Number(m[0]); }
      }
      continue;
    }
    if (curAlgo && (curField === "VISITED" || curField === "PATH")) {
      const pts = extractPoints(line);
      if (pts.length) {
        if (curField === "VISITED") res[curAlgo].visited.push(...pts);
        else res[curAlgo].path.push(...pts);
      }
    }
  }
  return { bfs: res.BFS, dfs: res.DFS };
}

function finalizeAlgo(algo, lengthMode) {
  const visitedCount = algo.visitedCount ?? algo.visited.length;
  const pathLength = algo.path.length
    ? (lengthMode === "steps" ? Math.max(0, algo.path.length - 1) : algo.path.length)
    : (algo.pathLength ?? 0);
  return { visited: algo.visited, path: algo.path, visitedCount, pathLength };
}

const args = parseArgs(process.argv);
const mapData = parseMap(fs.readFileSync(args.map, "utf8"));
let parsed;
if (args.bfs && args.dfs) {
  const combined = `[BFS]\n${fs.readFileSync(args.bfs, "utf8")}\n[DFS]\n${fs.readFileSync(args.dfs, "utf8")}`;
  parsed = parseResultText(combined);
} else {
  parsed = parseResultText(fs.readFileSync(args.result, "utf8"));
}

const payload = {
  ...mapData,
  lengthMode: args.lengthMode,
  bfs: finalizeAlgo(parsed.bfs, args.lengthMode),
  dfs: finalizeAlgo(parsed.dfs, args.lengthMode),
};

fs.mkdirSync(path.dirname(args.out), { recursive: true });
fs.writeFileSync(args.out, `window.BFS_DFS_REPORT_DATA = ${JSON.stringify(payload, null, 2)};\n`, "utf8");
console.log(`[txt_to_js] 已更新 ${args.out} | BFS: 長度=${payload.bfs.pathLength}, 走訪=${payload.bfs.visitedCount} | DFS: 長度=${payload.dfs.pathLength}, 走訪=${payload.dfs.visitedCount}`);
