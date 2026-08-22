#!/usr/bin/env bash
# Production start command for Railway (or any single-container host).
#
# Runs every ForgeData backend process in one container: the gateway is the
# only one bound to $PORT (what Railway actually routes traffic to); the 8
# internal services bind to 127.0.0.1 on their usual ports, exactly as in
# scripts/run-dev.sh, just without --reload.
#
# Trade-off worth knowing: this is one container, one process group. If an
# internal service crashes, the gateway's own /health still reports healthy
# (it only checks itself), so Railway will not restart the container for you
# — the routes that service handled will 502 until the whole thing restarts
# some other way. Fine for a small deployment; for real production traffic,
# the more robust (and more expensive) option is one Railway service per
# backend service instead of this bundled script. See docs/deployment.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Running database migrations..."
alembic upgrade head

echo "Starting internal services..."
uvicorn services.project_service.main:app --host 127.0.0.1 --port 8001 &
uvicorn services.file_service.main:app --host 127.0.0.1 --port 8002 &
uvicorn services.question_service.main:app --host 127.0.0.1 --port 8003 &
uvicorn services.evidence_service.main:app --host 127.0.0.1 --port 8004 &
uvicorn services.review_service.main:app --host 127.0.0.1 --port 8005 &
uvicorn services.relationship_service.main:app --host 127.0.0.1 --port 8006 &
uvicorn services.vision_service.main:app --host 127.0.0.1 --port 8007 &
uvicorn services.generation_service.main:app --host 127.0.0.1 --port 8008 &

BACKGROUND_PIDS=$(jobs -p)
trap 'kill $BACKGROUND_PIDS 2>/dev/null' EXIT

# Let the internal services finish binding before the gateway starts
# proxying to them — a request landing before an upstream is listening would
# otherwise surface as a 502 on the very first request after a deploy.
sleep 3

echo "Starting gateway on port ${PORT:-8000}..."
exec uvicorn gateway.main:app --host 0.0.0.0 --port "${PORT:-8000}"
