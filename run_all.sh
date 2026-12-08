#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

echo "====================================================================="
echo " AI-Powered Smart Inventory Management System - SMVITM Bantakal"
echo "====================================================================="

cleanup() {
  echo ""
  echo "Stopping servers..."
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  exit 0
}
trap cleanup INT TERM

echo "[1/2] Starting FastAPI Backend on http://0.0.0.0:8000 ..."
(cd "$ROOT_DIR/backend" && "$PYTHON_BIN" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
BACKEND_PID=$!

echo "[2/2] Starting Vite Frontend on http://0.0.0.0:5173 ..."
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 0.0.0.0) &
FRONTEND_PID=$!

echo ""
echo "Local URL : http://localhost:5173"
echo "API Docs  : http://localhost:8000/docs"
echo "Press Ctrl+C to stop both servers."
wait
