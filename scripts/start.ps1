$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    throw '请先按 README.md 安装依赖。'
}
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
    throw '请先在 frontend 目录执行 npm install 和 npm run build。'
}
$env:PYTHONPATH = Join-Path $projectRoot 'backend'
& '.venv/Scripts/python.exe' -m uvicorn algocheck.main:app --host 127.0.0.1 --port 8000
