# PyLaghu (`py-ide-light`) — Lightweight Python IDE

This lightweight Python IDE is designed for standalone projects, making it ideal when your primary IDEs are already tied to dedicated workspaces.

> **Version & Status (v1.0.0 — Initial Release):** Because PyLaghu is built to be lightweight, not all advanced IDE features are available yet, and you may encounter occasional bugs. Feedback and bug reports are welcome!

PyLaghu is a single-file desktop Python IDE built entirely with Python's standard library (`tkinter`, `subprocess`, `ast`, `re`, `json`, `shlex`, `threading`). It pairs a multi-tab code editor and project tree explorer with a persistent background Python session (`SESSION_RUNNER_CODE`), enabling interactive cell execution, line-by-line stepping, non-blocking background script runs, variable inspection, docstring lookup, and an integrated Git console.

👉 **View the complete documentation:**  
[**Interactive Tutorial & User Guide**](docs/asset_file_2.pdf) — Includes step-by-step examples, virtual environment setup, configuration, and keyboard shortcuts.

---

## 1. Quick Start

Because PyLaghu relies solely on Python's standard library, no third-party `pip` dependencies are required.

1. **Clone the repository:**
   ```bash
   git clone https://github.com/dghorai/py-ide-light.git
   cd py-ide-light
   ```
2. **Run PyLaghu:**
   ```bash
   python app.py
   ```
   *(Replace `app.py` with your main script filename if named differently.)*
   
   ```
   Alternatively, if you are running on Windows, you can double-click the pylaghuw.bat file to launch it directly.
   ```
---

## 2. Build

Build your own executable for your OS by following the [build guide](docs/BUILD.md).

---

## 3. Architecture & UI Layout

![PyLaghu IDE Architecture & UI Layout](docs/asset_file_1.png)

### Core Architectural Layers

PyLaghu operates on an event-driven, decoupled multi-process architecture:

```text
┌───────────────────────────────────────────────────────────────────────────────────┐
│                                PyLaghu Tkinter GUI                                 │
│                      Main Thread & Event Loop (Responsive UI)                     │
└─────────┬──────────────┬───────────────────────┬──────────────────────┬───────────┘
          │              │                       │                      │
          ▼              ▼                       ▼                      ▼
┌──────────────────┐ ┌──────────────────────┐ ┌──────────────────┐ ┌────────────────┐
│ Persistent       │ │ Non-Blocking Script  │ │ Automatic File   │ │ AST Diagnostics│
│ Session Runner   │ │ & Streamlit Worker   │ │ Watcher          │ │ Engine         │
│ Subprocess via   │ │ Threaded subprocess  │ │ Background disk  │ │ Syntax &       │
│ JSON-lines       │ │ with [Stop] control  │ │ poll / tab sync  │ │ Undefined Var  │
│ stdin/stdout     │ │                      │ │                  │ │ Red Underline  │
└──────────────────┘ └──────────────────────┘ └──────────────────┘ └────────────────┘
```

1. **Main Tkinter GUI (Event Loop):** Manages the responsive UI layout (File Tree, Code Editor with line numbers gutter, Find bar, Console/REPL, and Variable Explorer). It schedules operations without blocking user typing or interface interaction.
2. **Persistent Session Runner (`SESSION_RUNNER_CODE`):** An isolated subprocess executing on `stdin` / `stdout` using a JSON-lines protocol. It maintains state, imports, and variables continuously across cell executions (`# %%`), line-by-line stepping (`F10`), selection executions (`F9`), and the REPL console (`>>>`).
3. **Non-Blocking Background Worker (Subprocess Thread):** When running a full script or Streamlit app (`F5`), PyLaghu spawns a threaded background runner with streaming stdout/stderr outputs and a dedicated **Stop** button, preventing UI freezing during servers or long-running tasks.
4. **AST Diagnostics Engine:** Analyzes scripts statically as you type using Python's `ast` module to detect and highlight syntax errors and unresolved/undefined variables with red underlines.
5. **Automatic File Watcher:** Background polling mechanism that monitors project file modifications, deletions, moves, and additions on disk, automatically refreshing the tree view and open buffers.

---

## 4. Quick Features Summary

* **File Management:** Create, delete, **Rename...**, and **Move To...** files or folders via right-click on the tree view (with auto-refresh on disk changes).
* **Editor Ergonomics:** Line numbers gutter, 4-space indentation on `Tab` / `Shift+Tab`, auto-indent after `:`, comment toggling (`Ctrl+/`), and import-aware dot-autocomplete (`obj.`).
* **In-Editor Find (`Ctrl+F`):** Dedicated find bar with highlighting, active-match indicator, and Prev/Next cycling.
* **Diagnostics:** Real-time red underlines for syntax errors and unassigned/missing variables.
* **Flexible Execution:** Full script/Streamlit runs (`F5`) with **Stop** control, code cells (`Ctrl+Enter`), stepping (`F10`), selections (`F9`), function runs, and interactive `>>>` REPL.
* **Inspection:** Variable Explorer, table viewer grid window (DataFrames, arrays, dicts, lists), and docstring lookup (`Ctrl+I`).
* **Git Console:** Asynchronous Git commands with automatic workspace and tab refresh.

---

## 5. Citation

If you use **PyLaghu** in your work, project, or documentation, you can cite it as:

```text
Ghorai, D. (2026). PyLaghu — Lightweight Python IDE [Computer software; MIT License]. https://github.com/dghorai/py-ide-light
```

---

*For detailed setup, shortcuts, and troubleshooting, please open [**tutorial**](docs/asset_file_2.pdf).*
