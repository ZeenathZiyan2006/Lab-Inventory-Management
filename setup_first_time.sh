#!/usr/bin/env bash
set -e

echo "====================================================================="
echo " SMVITM Inventory System - Linux/macOS One-Time Dependency Installer"
echo "====================================================================="

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

"$PYTHON_BIN" -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)" || {
  echo "[ERROR] Python 3.10+ is required."
  exit 1
}

echo "[1/2] Installing Python backend dependencies..."
cd "$ROOT_DIR/backend"
"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r requirements.txt

echo "[2/2] Installing Node.js frontend dependencies & building..."
cd "$ROOT_DIR/frontend"
npm install
npm run build

echo "====================================================================="
echo " Setup complete! Run './run_all.sh' or 'python3 start.py' to launch."
echo "====================================================================="
