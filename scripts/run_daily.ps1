# One daily run of AussiePulse. Windows Task Scheduler can call this file.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
docker compose up -d
$env:PYTHONPATH = "src"
python -m aussiepulse.pipeline.run_daily
exit $LASTEXITCODE
