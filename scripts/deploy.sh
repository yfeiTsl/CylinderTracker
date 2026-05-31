#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="${1:-$PWD}"
DEPLOY_ROOT="${2:-/opt/CylinderTracker}"
PORT="${3:-5001}"

echo "[Deploy] SourceDir=${SOURCE_DIR}"
echo "[Deploy] DeployRoot=${DEPLOY_ROOT}"
echo "[Deploy] Port=${PORT}"

if [ ! -d "${SOURCE_DIR}" ]; then
  echo "Source directory not found: ${SOURCE_DIR}" >&2
  exit 1
fi

mkdir -p "${DEPLOY_ROOT}" "${DEPLOY_ROOT}/instance" "${DEPLOY_ROOT}/static/uploads/tasks" "${DEPLOY_ROOT}/logs"

echo "[Deploy] Syncing files with rsync..."
rsync -a --delete \
  --exclude '.git/' \
  --exclude 'venv/' \
  --exclude '__pycache__/' \
  --exclude 'instance/' \
  --exclude 'static/uploads/tasks/' \
  --exclude '.env' \
  "${SOURCE_DIR}/" "${DEPLOY_ROOT}/"

if [ ! -d "${DEPLOY_ROOT}/venv" ]; then
  echo "[Deploy] Creating virtual environment..."
  python3 -m venv "${DEPLOY_ROOT}/venv"
fi

echo "[Deploy] Installing dependencies..."
"${DEPLOY_ROOT}/venv/bin/python" -m pip install --upgrade pip
"${DEPLOY_ROOT}/venv/bin/python" -m pip install -r "${DEPLOY_ROOT}/requirements.txt"
"${DEPLOY_ROOT}/venv/bin/python" -m pip install waitress

if [ ! -f "${DEPLOY_ROOT}/.env" ]; then
  cp "${DEPLOY_ROOT}/.env.example" "${DEPLOY_ROOT}/.env"
  echo ".env was missing. Template created at ${DEPLOY_ROOT}/.env, fill it and rerun deploy." >&2
  exit 1
fi

echo "[Deploy] Stopping existing process on port ${PORT} (if any)..."
if command -v lsof >/dev/null 2>&1; then
  PIDS="$(lsof -ti tcp:"${PORT}" || true)"
  if [ -n "${PIDS}" ]; then
    kill -9 ${PIDS}
  fi
fi

echo "[Deploy] Starting service with waitress..."
nohup "${DEPLOY_ROOT}/venv/bin/waitress-serve" \
  --host=0.0.0.0 \
  --port="${PORT}" \
  wsgi:app > "${DEPLOY_ROOT}/logs/app.log" 2>&1 &

echo $! > "${DEPLOY_ROOT}/logs/app.pid"

echo "[Deploy] Verifying health endpoint..."
sleep 2
HEALTH_URL="http://127.0.0.1:${PORT}/healthz"
if command -v curl >/dev/null 2>&1; then
  HTTP_CODE="$(curl -s -o /tmp/cylindertracker_health.txt -w "%{http_code}" "${HEALTH_URL}" || true)"
  if [ "${HTTP_CODE}" != "200" ]; then
    echo "Health check failed with status ${HTTP_CODE}." >&2
    cat /tmp/cylindertracker_health.txt >&2 || true
    exit 1
  fi
fi

echo "[Deploy] Completed. App is healthy at ${HEALTH_URL}"
