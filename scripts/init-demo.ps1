param(
    [int]$Seed = 20261202,
    [switch]$SkipDocker
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "== ProofDesk 一键初始化演示环境 (Windows PowerShell) ==" -ForegroundColor Cyan

if (-not $SkipDocker) {
    Write-Host "[1/2] 检查并启动本地 PostgreSQL 容器..." -ForegroundColor Yellow
    Push-Location $RepoRoot
    try {
        docker compose up -d postgres
    } finally {
        Pop-Location
    }
}

$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "[2/2] 执行数据库迁移、确定性种子入库与 20 案 Mock 基线评测..." -ForegroundColor Yellow
Push-Location (Join-Path $RepoRoot "backend")
try {
    & $PythonExe -m app.scripts.init_demo --seed $Seed
    if ($LASTEXITCODE -ne 0) {
        throw "init_demo 执行失败，退出码: $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

Write-Host "== ProofDesk 演示数据初始化完成！可启动前后端访问 #overview ~ #evaluation ==" -ForegroundColor Green
