# Run all ForgeData backend services as DETACHED processes.
#
# Launches each service with Start-Process so they outlive the shell that
# started them — closing this terminal leaves the stack running. (The earlier
# Start-Job version tied every service to the calling session, so they all
# died with it.) Use scripts/run-dev.sh for a foreground stack instead.
# Per-service logs land in backend/.logs/<service>.log.
#
# Usage (from backend/):  .\scripts\run-dev-detached.ps1
# Stop with:              .\scripts\stop-dev.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$python = Join-Path $PWD ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "No venv found at $python - create it first: python3.12 -m venv .venv"
}

$logDir = Join-Path $PWD ".logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$ports = @(8000, 8001, 8002, 8003, 8004, 8005, 8006, 8007, 8008)
foreach ($port in $ports) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}
Start-Sleep -Seconds 1

$services = @(
    @{ name = "project";  module = "services.project_service.main:app";      port = 8001 },
    @{ name = "file";     module = "services.file_service.main:app";         port = 8002 },
    @{ name = "question"; module = "services.question_service.main:app";     port = 8003 },
    @{ name = "evidence"; module = "services.evidence_service.main:app";     port = 8004 },
    @{ name = "review";   module = "services.review_service.main:app";       port = 8005 },
    @{ name = "relation"; module = "services.relationship_service.main:app"; port = 8006 },
    @{ name = "vision";   module = "services.vision_service.main:app";       port = 8007 },
    @{ name = "generate"; module = "services.generation_service.main:app";   port = 8008 },
    @{ name = "gateway";  module = "gateway.main:app";                       port = 8000 }
)

foreach ($svc in $services) {
    $name = $svc.name
    $outLog = Join-Path $logDir ($name + ".log")
    $errLog = Join-Path $logDir ($name + ".err.log")
    $argList = @("-m", "uvicorn", $svc.module, "--port", $svc.port)
    $proc = Start-Process -FilePath $python -ArgumentList $argList -WorkingDirectory $PWD -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
    Write-Host ("{0,-9} :{1}  pid {2}" -f $name, $svc.port, $proc.Id)
}

Write-Host ""
Write-Host "Logs: backend\.logs\<service>.err.log"
Write-Host "Wait ~10s, then check: curl http://127.0.0.1:8000/health"
Write-Host "Stop with: .\scripts\stop-dev.ps1"
