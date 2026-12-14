# Build & Run Guide — `pylaghu` (`py-ide-light`)

This document explains how to run `pylaghu` from source or build a standalone executable on **Windows**, **macOS**, or **Linux**.

---

## 1. Prerequisites

* **Python 3.10+** installed and available on your `PATH`.
* **Git** to clone the repository.
* **Linux users only:** Ensure Tk support is installed for `tkinter`:
  * **Debian / Ubuntu:** `sudo apt update && sudo apt install python3-tk`
  * **Fedora:** `sudo dnf install python3-tkinter`
  * **Arch:** `sudo pacman -S tk`
* **No third-party runtime packages are required.** All runtime dependencies come from the Python standard library.

---

## 2. Clone the Repository

```bash
git clone <your-repo-url>
cd py-ide-light
```

Verify the project structure before proceeding:

py-ide-light/
├── docs/
├── pylaghu/
│   ├── __init__.py
│   └── gui.py
├── app.py
├── build.py
├── pylaghuw.bat
├── LICENSE
└── README.md

---

## 3. Set Up a Virtual Environment

Create and activate a clean virtual environment inside the project root:

Windows (Command Prompt):
    ```bash
    python -m venv .venv
    .venv\Scripts\activate
    ```

Windows (PowerShell):
    ```bash
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    ```

macOS / Linux:
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

---

## 4. Build a Standalone Executable


Building produces a native executable for the operating system you run the build on (.exe on Windows, native binary on macOS/Linux).

1. Install PyInstaller in your active virtual environment:
    ```bash
    pip install pyinstaller
    ```
    
2. Run the build script:
    ```bash
    python build.py
    ```

3. Locate the output binary:
    - Windows: dist\pylaghu.exe
    - macOS / Linux: dist/pylaghu

---

## 5. Verify & Share the Build


1. Test from a terminal first so any startup errors remain visible:
    - Windows: .\dist\pylaghu.exe
    - macOS / Linux: ./dist/pylaghu

2. Permissions on macOS / Linux: If copying the binary to another machine, ensure it remains executable:
    ```bash
    chmod +x dist/pylaghu
    ```
    
3. Clean rebuilds: build.py automatically passes --clean --noconfirm, overwriting previous build/ and dist/ outputs cleanly.

