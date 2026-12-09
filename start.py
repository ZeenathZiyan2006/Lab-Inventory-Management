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


def _frontend_needs_rebuild() -> bool:
    if "--build" in sys.argv or not os.path.isfile(DIST_INDEX):
        return True
    dist_mtime = os.path.getmtime(DIST_INDEX)
    src_dir = os.path.join(FRONTEND_DIR, "src")
    for root, _, files in os.walk(src_dir):
        for fname in files:
            if os.path.getmtime(os.path.join(root, fname)) > dist_mtime:
                return True
    pkg_json = os.path.join(FRONTEND_DIR, "package.json")
    if os.path.isfile(pkg_json) and os.path.getmtime(pkg_json) > dist_mtime:
        return True
    return False


def ensure_frontend_built():
    if not _frontend_needs_rebuild():
        return
    print("[setup] Building React frontend production bundle...")
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    if not os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules")):
        subprocess.check_call([npm_cmd, "install"], cwd=FRONTEND_DIR)
    subprocess.check_call([npm_cmd, "run", "build"], cwd=FRONTEND_DIR)


def _pick_python() -> str:
    """Prefer project virtualenv if user invokes system python."""
    candidates = [
        os.path.join(ROOT_DIR, ".venv", "Scripts", "python.exe"),
        os.path.join(ROOT_DIR, ".venv", "bin", "python"),
        os.path.join(BACKEND_DIR, ".venv", "Scripts", "python.exe"),
        os.path.join(BACKEND_DIR, ".venv", "bin", "python"),
        os.path.join(BACKEND_DIR, "venv", "Scripts", "python.exe"),
        os.path.join(BACKEND_DIR, "venv", "bin", "python"),
    ]
    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    return sys.executable


def ensure_backend_deps(py_exe: str):
    try:
        subprocess.check_call(
            [py_exe, "-c", "import fastapi, uvicorn, sqlalchemy, pydantic_settings"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        print("[setup] Installing backend Python dependencies from requirements.txt...")
        subprocess.check_call([py_exe, "-m", "pip", "install", "-r", "requirements.txt"], cwd=BACKEND_DIR)


def main():
    py_exe = _pick_python()
    ensure_backend_deps(py_exe)
    ensure_frontend_built()

    port = os.environ.get("PORT", "8000")
    host = os.environ.get("HOST", "0.0.0.0")
    url = f"http://localhost:{port}"

    print("=====================================================================")
    print(" SMVITM Smart Lab Inventory & Exchange System (Universal Mode)")
    print(f" App + API URL : {url}")
    print(f" Swagger Docs  : {url}/docs")
    print(" Universal Passwords: Demo@123")
    print("=====================================================================")

    if "--no-browser" not in sys.argv and os.environ.get("PORT") is None:
        Timer(2.0, lambda: webbrowser.open(url)).start()

    cmd = [
        py_exe, "-m", "uvicorn",
        "app.main:app",
        "--host", host,
        "--port", str(port),
    ]
    subprocess.check_call(cmd, cwd=BACKEND_DIR)


if __name__ == "__main__":
    main()
