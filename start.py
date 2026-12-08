#!/usr/bin/env python3
"""
Universal Cross-Platform Launcher for SMVITM Smart Inventory Management System.
Runs anywhere (Windows, macOS, Linux, Cloud VM) on a single port (default 8000 or $PORT),
serving both the FastAPI backend and the React frontend build.
"""
import os
import sys
import subprocess
import webbrowser
from threading import Timer

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
DIST_INDEX = os.path.join(FRONTEND_DIR, "dist", "index.html")


def ensure_frontend_built():
    if os.path.isfile(DIST_INDEX):
        return
    print("[setup] Building React frontend production bundle...")
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    if not os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules")):
        subprocess.check_call([npm_cmd, "install"], cwd=FRONTEND_DIR)
    subprocess.check_call([npm_cmd, "run", "build"], cwd=FRONTEND_DIR)


def main():
    if "--build" in sys.argv or not os.path.isfile(DIST_INDEX):
        ensure_frontend_built()

    port = os.environ.get("PORT", "8000")
    host = os.environ.get("HOST", "0.0.0.0")
    url = f"http://localhost:{port}"

    print("=====================================================================")
    print(" SMVITM AI-Powered Smart Inventory Management System (Universal Mode)")
    print(f" App + API URL : {url}")
    print(f" Swagger Docs  : {url}/docs")
    print("=====================================================================")

    if "--no-browser" not in sys.argv and os.environ.get("PORT") is None:
        Timer(2.0, lambda: webbrowser.open(url)).start()

    cmd = [
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", host,
        "--port", str(port),
    ]
    subprocess.check_call(cmd, cwd=BACKEND_DIR)


if __name__ == "__main__":
    main()
