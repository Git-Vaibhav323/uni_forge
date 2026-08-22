#!/usr/bin/env bash
# Run all ForgeData backend services in the foreground of this shell.
#
# Every service is started as a background child, then `wait` blocks until they
# exit — so the whole stack lives and dies with this one process, which is what
# both a plain terminal and a process supervisor expect. Per-service logs go to
# backend/.logs/<service>.err.log.
#
# Usage (from backend/):  ./scripts/run-dev.sh   (Ctrl-C stops everything)

set -euo pipefail
cd "$(dirname "$0")/.."

# The venv's python — .exe on Windows (Git Bash), plain binary elsewhere.
if [ -x ".venv/Scripts/python.exe" ]; then
  PYTHON=".venv/Scripts/python.exe"
elif [ -x ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
else
  echo "No venv found - create it first: python3.12 -m venv .venv" >&2
  exit 1
fi

mkdir -p .logs

start() {
  local name="$1" module="$2" port="$3"
  "$PYTHON" -m uvicorn "$module" --port "$port" \
    >".logs/${name}.log" 2>".logs/${name}.err.log" &
  echo "${name} :${port}  pid $!"
}

# Stop anything already holding the ports, so a re-run is safe.
trap 'echo; echo "stopping..."; kill 0 2>/dev/null; exit 0' INT TERM

start project  services.project_service.main:app      8001
start file     services.file_service.main:app         8002
start question services.question_service.main:app     8003
start evidence services.evidence_service.main:app     8004
start review   services.review_service.main:app       8005
start relation services.relationship_service.main:app 8006
start vision   services.vision_service.main:app       8007
start generate services.generation_service.main:app   8008
start gateway  gateway.main:app                       8000

echo
echo "Logs: backend/.logs/<service>.err.log"
echo "Ctrl-C stops all services."
wait
