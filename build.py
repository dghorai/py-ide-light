# -*- coding: utf-8 -*-
"""
Created on Mon Dec 14 23:43:28 2026

@author: Debabrata Ghorai, PhD

This lightweight Python IDE is designed for standalone projects, making it 
ideal when your primary IDEs are already tied to dedicated workspaces.

"""

import platform
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent
    entry = root / "app.py"

    if not entry.exists():
        print(f"Error: {entry} not found.", file=sys.stderr)
        return 1

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--paths",
        str(root),
        "--hidden-import",
        "tkinter",
        "--hidden-import",
        "tkinter.ttk",
        "--hidden-import",
        "tkinter.filedialog",
        "--hidden-import",
        "tkinter.messagebox",
        "--hidden-import",
        "tkinter.scrolledtext",
        "--hidden-import",
        "tkinter.simpledialog",
        "--name",
        "pylaghu",
        str(entry),
    ]

    print(f"Building pylaghu on {platform.system()} ({platform.machine()})...")
    result = subprocess.run(cmd, cwd=root)
    if result.returncode == 0:
        exe_name = "pylaghu.exe" if sys.platform.startswith("win") else "pylaghu"
        print(f"Done. Executable created at: {root / 'dist' / exe_name}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())