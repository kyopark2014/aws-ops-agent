#!/usr/bin/env bash
# Local build + run: frontend (npm) then FastAPI (uvicorn) on 127.0.0.1:8501
# The UI is local-only: it binds to loopback and prints the URL to open.
# If the port is already in use, the existing process is stopped first.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8501}"

cd "$ROOT"

if [[ ! -f config.json && -z "${OPS_AGENT_SPACE_ID:-}" ]]; then
  echo "WARN: config.json not found. Run installer.py first, or set OPS_AGENT_SPACE_ID." >&2
fi

echo "==> Frontend build (application/web)"
cd application/web
npm install
npm run build
cd "$ROOT"

echo "==> Freeing port ${PORT} if occupied"
if command -v lsof >/dev/null 2>&1; then
  PIDS="$(lsof -tiTCP:"${PORT}" -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "${PIDS}" ]]; then
    echo "    Port ${PORT} in use by PID(s): ${PIDS} — killing"
    # shellcheck disable=SC2086
    kill ${PIDS} 2>/dev/null || true
    sleep 1
    PIDS="$(lsof -tiTCP:"${PORT}" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "${PIDS}" ]]; then
      # shellcheck disable=SC2086
      kill -9 ${PIDS} 2>/dev/null || true
      sleep 0.5
    fi
  else
    echo "    Port ${PORT} is free"
  fi
else
  echo "    lsof not found; skipping port check"
fi

# Use an interpreter that actually has the dependencies: PATH `python3` may be a different
# Homebrew version than the one pip installed into (python3 here lacked uvicorn).
PYTHON=""
for candidate in python3.13 python3; do
  if command -v "${candidate}" >/dev/null 2>&1 && "${candidate}" -c "import fastapi, uvicorn, boto3" >/dev/null 2>&1; then
    PYTHON="${candidate}"
    break
  fi
done
if [[ -z "${PYTHON}" ]]; then
  FALLBACK="$(command -v python3.13 || command -v python3 || true)"
  if [[ -z "${FALLBACK}" ]]; then
    echo "ERROR: python3 not found" >&2
    exit 1
  fi
  echo "==> Installing Python dependencies (${FALLBACK})"
  "${FALLBACK}" -m pip install -r application/requirements.txt
  PYTHON="${FALLBACK}"
fi

echo "==> Starting Ops Agent UI on 127.0.0.1:${PORT} (${PYTHON})"
exec "${PYTHON}" -u application/run.py --port "${PORT}"
