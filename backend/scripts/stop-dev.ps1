# Stop every ForgeData backend service started by run-dev-detached.ps1.
# Usage (from backend/):  .\scripts\stop-dev.ps1

foreach ($port in 8000, 8001, 8002, 8003, 8004, 8005, 8006, 8007, 8008) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object {
      Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
      Write-Host "stopped :$port (pid $($_.OwningProcess))"
    }
}
