<#
.SYNOPSIS
  一鍵串接腳本：Python 地圖 (.txt) -> C 語言 BFS/DFS (.txt) -> 自動作圖與互動網頁資料更新

.EXAMPLE
  # 直接使用內建範例（或 config.json 指定的隊友檔案）
  .\run_all.ps1

.EXAMPLE
  # 拿到隊友檔案後直接指定檔案跑
  .\run_all.ps1 -MapFile .\map.txt -CSource .\bfs_dfs.c

.EXAMPLE
  # 若隊友已直接給你 map.txt 與 result.txt，跳過編譯直接作圖
  .\run_all.ps1 -MapFile .\map.txt -ResultFile .\result.txt -SkipCompile
#>

param(
    [string]$MapScript = "",
    [string]$MapFile = "",
    [string]$CSource = "",
    [string]$ResultFile = "",
    [string]$BfsFile = "",
    [string]$DfsFile = "",
    [string]$OutDir = "output",
    [ValidateSet("steps", "cells")]
    [string]$LengthMode = "steps",
    [switch]$SkipCompile,
    [switch]$Gif
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

# 讀取 config.json 作為預設值
$cfgPath = Join-Path $ProjectRoot "config.json"
$cfg = if (Test-Path $cfgPath) { Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }

if (-not $MapFile)   { $MapFile   = if ($cfg) { $cfg.map_file } else { "demo/sample_map.txt" } }
if (-not $CSource)   { $CSource   = if ($cfg) { $cfg.c_source_file } else { "demo/demo_bfs_dfs.c" } }
if (-not $ResultFile){ $ResultFile= if ($cfg) { $cfg.result_file } else { "demo/sample_result.txt" } }
if (-not $MapScript -and $cfg -and $cfg.map_python_script) { $MapScript = $cfg.map_python_script }

function Find-Python {
    foreach ($cmd in @("py", "python", "python3")) {
        $found = Get-Command $cmd -ErrorAction SilentlyContinue
        if ($found -and ($found.Source -notlike "*WindowsApps*")) {
            return $found.Source
        }
    }
    return $null
}

function Find-Gcc {
    $cmd = Get-Command gcc -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        "C:\Program Files\CodeBlocks\MinGW\bin\gcc.exe",
        "C:\Program Files (x86)\CodeBlocks\MinGW\bin\gcc.exe",
        "C:\msys64\ucrt64\bin\gcc.exe",
        "C:\msys64\mingw64\bin\gcc.exe",
        "C:\MinGW\bin\gcc.exe",
        "C:\TDM-GCC-64\bin\gcc.exe"
    )
    foreach ($p in $candidates) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

$pythonExe = Find-Python
$gccExe = Find-Gcc

Write-Host "=== BFS / DFS 期末報告 .txt 串接與作圖流程 ===" -ForegroundColor Cyan

# Step 1: 產生或確認地圖 map.txt
if ($MapScript -and (Test-Path $MapScript) -and $pythonExe -and (-not (Test-Path $MapFile))) {
    Write-Host "[1/4] 執行 Python 地圖程式：$MapScript" -ForegroundColor Yellow
    & $pythonExe $MapScript --out $MapFile
} elseif (Test-Path $MapFile) {
    Write-Host "[1/4] 使用地圖檔案：$MapFile" -ForegroundColor Green
} else {
    throw "找不到地圖檔 $MapFile，且無法執行 $MapScript（請確認檔案存在或已安裝 Python）。"
}

# Step 2: 編譯並執行 C 語言 BFS/DFS（除非 -SkipCompile 或已指定分檔結果）
if (-not $SkipCompile -and -not ($BfsFile -and $DfsFile)) {
    if (-not (Test-Path $CSource)) {
        throw "找不到 C 原始碼：$CSource"
    }
    if (-not $gccExe) {
        throw "找不到 gcc 編譯器（未在 PATH 或 CodeBlocks/MinGW 找到）。若已手動產生結果檔，請加上 -SkipCompile。"
    }
    $exePath = if ($cfg -and $cfg.c_executable) { $cfg.c_executable } else { "demo/bfs_dfs.exe" }
    Write-Host "[2/4] 編譯 C 程式 ($gccExe)：$CSource -> $exePath" -ForegroundColor Yellow
    & $gccExe -O2 -Wall $CSource -o $exePath
    if ($LASTEXITCODE -ne 0) { throw "C 程式編譯失敗！" }

    Write-Host "[2/4] 執行 $exePath 並輸出至 $ResultFile ..." -ForegroundColor Yellow
    $resDir = Split-Path -Parent $ResultFile
    if ($resDir -and -not (Test-Path $resDir)) { New-Item -ItemType Directory -Path $resDir -Force | Out-Null }
    & $exePath $MapFile | Out-File -FilePath $ResultFile -Encoding utf8
    if ($LASTEXITCODE -ne 0) { throw "C 程式執行失敗！" }
} else {
    Write-Host "[2/4] 跳過 C 編譯，直接讀取既有結果檔。" -ForegroundColor Green
}

# Step 3: 轉換 .txt 成 output/report_data.js（用純 PowerShell，免 Python 也能驅動 visualizer.html！）
Write-Host "[3/4] 同步資料至 $OutDir/report_data.js（供免安裝網頁版 visualizer.html 使用）" -ForegroundColor Yellow
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$nodeExe = (Get-Command node -ErrorAction SilentlyContinue).Source
if ($nodeExe -and (Test-Path (Join-Path $ProjectRoot "txt_to_js.mjs"))) {
    $nodeArgs = @("txt_to_js.mjs", "--map", $MapFile, "--out", (Join-Path $OutDir "report_data.js"), "--length-mode", $LengthMode)
    if ($BfsFile -and $DfsFile) {
        $nodeArgs += @("--bfs", $BfsFile, "--dfs", $DfsFile)
    } else {
        $nodeArgs += @("--result", $ResultFile)
    }
    & $nodeExe @nodeArgs
}

# Step 4: 若有安裝 Python + matplotlib，自動輸出 300 DPI PNG 圖片
if ($pythonExe) {
    $hasMpl = $false
    try {
        & $pythonExe -c "import matplotlib, numpy" 2>$null
        if ($LASTEXITCODE -eq 0) { $hasMpl = $true }
    } catch { $hasMpl = $false }

    if ($hasMpl) {
        Write-Host "[4/4] 執行 Python 作圖程式輸出高解析 PNG..." -ForegroundColor Yellow
        $pyArgs = @("plot_results.py", "--map", $MapFile, "--out-dir", $OutDir, "--length-mode", $LengthMode)
        if ($BfsFile -and $DfsFile) {
            $pyArgs += @("--bfs", $BfsFile, "--dfs", $DfsFile)
        } else {
            $pyArgs += @("--result", $ResultFile)
        }
        if ($Gif) { $pyArgs += "--gif" }
        & $pythonExe @pyArgs
    } else {
        Write-Host "[4/4] 已偵測到 Python，但尚未安裝 matplotlib/numpy。" -ForegroundColor DarkYellow
        Write-Host "      安裝指令：pip install -r requirements.txt" -ForegroundColor DarkYellow
        Write-Host "      （現在也可以直接雙擊開啟 visualizer.html 檢視並匯出高解析 PNG！）" -ForegroundColor Cyan
    }
} else {
    Write-Host "[4/4] 本機尚未安裝 Python（已略過 matplotlib 自動出圖）。" -ForegroundColor DarkYellow
    Write-Host "      -> 你可以直接雙擊開啟 visualizer.html，立即檢視結果、播放動畫並一鍵匯出高解析 PNG！" -ForegroundColor Cyan
    Write-Host "      -> 若之後安裝了 Python，執行 pip install -r requirements.txt 後再跑本腳本即可全自動產出 PNG。" -ForegroundColor DarkYellow
}

Write-Host "`n完成！輸出位置：$ProjectRoot\$OutDir" -ForegroundColor Green
