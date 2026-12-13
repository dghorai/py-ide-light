# -*- coding: utf-8 -*-
"""
Created on Sun Dec 13 10:19:48 2026

@author: Debabrata Ghorai, PhD

This lightweight Python IDE is designed for standalone projects, making it 
ideal when your primary IDEs are already tied to dedicated workspaces.

"""

from __future__ import annotations

import ast
import builtins
from datetime import datetime
import json
import keyword
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
import threading
import traceback
import tkinter as tk
from tkinter import (
    filedialog, messagebox, scrolledtext, 
    simpledialog, ttk
)
from . import __version__


APP_DIR = Path(__file__).resolve().parent
LOG_FILE = APP_DIR / "pylaghu_error.log"
VENV_CONFIG_FILE = APP_DIR / "pylaghu_venvs.json"

# Blue highlight colors for editor tags
STEP_HIGHLIGHT_BG = "#93c5fd"
STEP_HIGHLIGHT_FG = "#0f172a"
CELL_HIGHLIGHT_BG = "#bfdbfe"
SELECTION_BG = "#2563eb"
SELECTION_FG = "#ffffff"
FIND_MATCH_BG = "#fde047"
FIND_MATCH_FG = "#0f172a"

# Syntax coloring palette
SYNTAX_COLORS = {
    "keyword": "#7e22ce",
    "class_name": "#0e7490",
    "func_name": "#4338ca",
    "imported_lib": "#1d4ed8",
    "string": "#047857",
    "comment": "#64748b",
    "variable": "#1e293b",
    "error": "#dc2626",
}

PYTHON_KEYWORDS = set(keyword.kwlist) | {"True", "False", "None"}
BUILTIN_NAMES = set(dir(builtins))

SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    ".env",
    "node_modules",
    ".idea",
    ".vscode",
}

SKIP_EXTS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".exe",
    ".dll",
    ".pyc",
}

CANDIDATE_VENV_NAMES = (".venv", "venv", ".env", "env")
CELL_MARKER_RE = re.compile(r"^\s*#(?:\s*%%|\s*In\[[^\]]*\]:?)")

SESSION_RUNNER_CODE = """
import contextlib
import importlib
import inspect
import io
import json
import pkgutil
import sys
import traceback

session_globals = {"__name__": "__pylaghu_session__"}


def _summarize_var(name, obj):
    tname = type(obj).__name__
    mod = type(obj).__module__
    full_type = f"{mod}.{tname}" if mod and mod != "builtins" else tname
    kind = "scalar"
    size_str = "-"

    if hasattr(obj, "shape") and hasattr(obj, "head") and "pandas" in mod:
        kind = "dataframe" if hasattr(obj, "columns") else "series"
        size_str = str(obj.shape)
        val_preview = f"cols={list(obj.columns)}" if hasattr(obj, "columns") else f"name={getattr(obj, 'name', '')}"
    elif hasattr(obj, "shape") and "numpy" in mod:
        kind = "ndarray"
        size_str = str(obj.shape)
        val_preview = f"dtype={getattr(obj, 'dtype', '')} {repr(obj)[:120]}"
    elif isinstance(obj, dict):
        kind = "dict"
        size_str = f"{len(obj)} keys"
        val_preview = repr(obj)[:140]
    elif isinstance(obj, (list, tuple, set)):
        kind = "seq"
        size_str = f"{len(obj)} items"
        val_preview = repr(obj)[:140]
    else:
        val_preview = repr(obj)[:140]

    return {
        "name": name,
        "type": full_type,
        "size": size_str,
        "value": val_preview.replace("\\n", " "),
        "kind": kind,
    }


def _list_vars():
    items = []
    for k, v in list(session_globals.items()):
        if k.startswith("__"):
            continue
        if inspect.ismodule(v):
            continue
        try:
            items.append(_summarize_var(k, v))
        except Exception as exc:
            items.append({"name": k, "type": type(v).__name__, "size": "?", "value": f"<error: {exc}>", "kind": "scalar"})
    return items


def _extract_table(obj, max_rows=500):
    mod = type(obj).__module__
    if hasattr(obj, "shape") and hasattr(obj, "iloc") and "pandas" in mod:
        sub = obj.iloc[:max_rows]
        if hasattr(sub, "columns"):
            cols = ["index"] + [str(c) for c in sub.columns]
            rows = []
            for idx, row in zip(sub.index, sub.itertuples(index=False, name=None)):
                rows.append([str(idx)] + [str(x) for x in row])
            return {"title": f"DataFrame ({obj.shape[0]} x {obj.shape[1]})", "columns": cols, "rows": rows}
        else:
            cols = ["index", str(getattr(sub, "name", "value"))]
            rows = [[str(idx), str(val)] for idx, val in zip(sub.index, sub.tolist())]
            return {"title": f"Series ({len(obj)})", "columns": cols, "rows": rows}

    if hasattr(obj, "shape") and "numpy" in mod:
        arr = obj
        if arr.ndim == 0:
            return {"title": "NumPy Scalar", "columns": ["value"], "rows": [[str(arr.item())]]}
        if arr.ndim == 1:
            sub = arr[:max_rows]
            return {
                "title": f"ndarray {arr.shape} ({arr.dtype})",
                "columns": ["index", "value"],
                "rows": [[str(i), str(v)] for i, v in enumerate(sub.tolist())],
            }
        if arr.ndim == 2:
            sub = arr[:max_rows, :50]
            cols = ["row"] + [f"col_{j}" for j in range(sub.shape[1])]
            rows = [[str(i)] + [str(x) for x in r] for i, r in enumerate(sub.tolist())]
            return {"title": f"ndarray {arr.shape} ({arr.dtype})", "columns": cols, "rows": rows}
        return {"title": f"ndarray {arr.shape}", "columns": ["repr"], "rows": [[repr(arr)[:4000]]]}

    if isinstance(obj, dict):
        items = list(obj.items())[:max_rows]
        return {
            "title": f"dict ({len(obj)} keys)",
            "columns": ["key", "type", "value"],
            "rows": [[str(k), type(v).__name__, repr(v)[:300]] for k, v in items],
        }

    if isinstance(obj, (list, tuple, set)):
        seq = list(obj)[:max_rows]
        return {
            "title": f"{type(obj).__name__} ({len(obj)} items)",
            "columns": ["index", "type", "value"],
            "rows": [[str(i), type(v).__name__, repr(v)[:300]] for i, v in enumerate(seq)],
        }

    return {
        "title": f"{type(obj).__name__}",
        "columns": ["attribute / repr"],
        "rows": [[repr(obj)[:4000]]],
    }


def _format_text_inspect(obj):
    mod = type(obj).__module__
    if hasattr(obj, "shape") and hasattr(obj, "head") and "pandas" in mod:
        parts = [f"Type: {mod}.{type(obj).__name__} | Shape: {obj.shape}"]
        if hasattr(obj, "columns"):
            parts.append(f"Columns: {list(obj.columns)}")
        if hasattr(obj, "dtypes"):
            parts.append("Dtypes:\\n" + obj.dtypes.to_string())
        try:
            parts.append("Head(15):\\n" + obj.head(15).to_string())
        except Exception:
            parts.append(repr(obj))
        return "\\n".join(parts)
    return repr(obj)


def _doc_lookup(symbol):
    try:
        obj = eval(compile(symbol, "<doc>", "eval"), session_globals)
    except Exception:
        try:
            obj = getattr(builtins, symbol)
        except Exception as exc:
            return f"Could not resolve '{symbol}' in current session or builtins.\\n({exc})"

    lines = [f"Object: {symbol}", f"Type: {type(obj).__module__}.{type(obj).__name__}"]
    try:
        sig = inspect.signature(obj)
        lines.append(f"Signature: {symbol}{sig}")
    except Exception:
        pass
    try:
        src_file = inspect.getsourcefile(obj)
        if src_file:
            lines.append(f"Source: {src_file}")
    except Exception:
        pass
    doc = inspect.getdoc(obj)
    lines.append("\\nDocstring:\\n" + (doc if doc else "(No docstring available)"))
    return "\\n".join(lines)


def _resolve_target_for_attr(target_expr, import_module_hint=""):
    if target_expr:
        try:
            return eval(compile(target_expr, "<attr>", "eval"), session_globals)
        except Exception:
            pass

    mod_name = (import_module_hint or target_expr).strip()
    if mod_name:
        try:
            return importlib.import_module(mod_name)
        except Exception:
            parts = mod_name.split(".")
            if len(parts) > 1:
                try:
                    parent = importlib.import_module(".".join(parts[:-1]))
                    return getattr(parent, parts[-1])
                except Exception:
                    pass
    return None


def _complete_attr(target_expr, import_module_hint="", prefix="", include_private=False):
    obj = _resolve_target_for_attr(target_expr, import_module_hint=import_module_hint)
    if obj is None:
        return []

    names = set()
    try:
        names.update(dir(obj))
    except Exception:
        pass

    if inspect.ismodule(obj) and hasattr(obj, "__path__"):
        try:
            for _importer, modname, _ispkg in pkgutil.iter_modules(obj.__path__):
                names.add(modname)
        except Exception:
            pass

    entries = []
    for name in sorted(names):
        if not name or not name.isidentifier():
            continue
        if not include_private and name.startswith("_"):
            continue
        if prefix and not name.startswith(prefix):
            continue

        kind = "attr"
        suffix = ""
        try:
            attr_val = getattr(obj, name)
            if inspect.ismodule(attr_val):
                kind = "module"
            elif inspect.isclass(attr_val):
                kind = "class"
                suffix = "()"
            elif callable(attr_val):
                kind = "func"
                suffix = "()"
        except Exception:
            pass

        entries.append({"name": name, "kind": kind, "suffix": suffix})
        if len(entries) >= 250:
            break

    priority = {"func": 0, "class": 1, "module": 2, "attr": 3}
    entries.sort(key=lambda item: (priority.get(item["kind"], 9), item["name"].lower()))
    return entries


for raw in sys.stdin:
    raw = raw.strip()
    if not raw:
        continue
    try:
        msg = json.loads(raw)
        cmd = msg.get("cmd")

        if cmd == "vars":
            sys.stdout.write(json.dumps({"ok": True, "vars": _list_vars()}) + "\\n")
            sys.stdout.flush()
            continue

        if cmd == "complete":
            target_expr = msg.get("target", "").strip()
            import_hint = msg.get("import_module", "").strip()
            prefix = msg.get("prefix", "").strip()
            include_private = bool(msg.get("include_private", False))
            items = _complete_attr(
                target_expr,
                import_module_hint=import_hint,
                prefix=prefix,
                include_private=include_private,
            )
            sys.stdout.write(json.dumps({"ok": True, "items": items}) + "\\n")
            sys.stdout.flush()
            continue

        if cmd == "table":
            expr = msg.get("expr", "").strip()
            max_rows = int(msg.get("max_rows", 500))
            try:
                val = eval(compile(expr, "<table_viewer>", "eval"), session_globals)
                table_data = _extract_table(val, max_rows=max_rows)
                resp = {"ok": True, "table": table_data, "error": None}
            except Exception:
                resp = {"ok": False, "table": None, "error": traceback.format_exc()}
            sys.stdout.write(json.dumps(resp) + "\\n")
            sys.stdout.flush()
            continue

        if cmd == "inspect":
            expr = msg.get("expr", "").strip()
            buf_out = io.StringIO()
            err_text = None
            with contextlib.redirect_stdout(buf_out):
                try:
                    val = eval(compile(expr, "<explorer>", "eval"), session_globals)
                    print(_format_text_inspect(val))
                except Exception:
                    err_text = traceback.format_exc()
            sys.stdout.write(json.dumps({"ok": err_text is None, "output": buf_out.getvalue(), "error": err_text}) + "\\n")
            sys.stdout.flush()
            continue

        if cmd == "doc":
            sym = msg.get("symbol", "").strip()
            sys.stdout.write(json.dumps({"ok": True, "doc": _doc_lookup(sym)}) + "\\n")
            sys.stdout.flush()
            continue

        code = msg.get("code", "")
        mode = msg.get("mode", "exec")
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        err_text = None

        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            try:
                if mode == "eval":
                    val = eval(compile(code, "<pylaghu>", "eval"), session_globals)
                    if val is not None:
                        print(repr(val))
                else:
                    exec(compile(code, "<pylaghu>", "exec"), session_globals)
            except Exception:
                err_text = traceback.format_exc()

        resp = {
            "ok": err_text is None,
            "stdout": buf_out.getvalue(),
            "stderr": buf_err.getvalue(),
            "error": err_text,
        }
    except Exception as exc:
        resp = {
            "ok": False,
            "stdout": "",
            "stderr": "",
            "error": f"Runner protocol error: {exc}",
        }

    sys.stdout.write(json.dumps(resp) + "\\n")
    sys.stdout.flush()
"""


def log_exception(exc_type: type[BaseException], exc_value: BaseException, exc_tb: object) -> None:
    formatted = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    timestamp = datetime.now().isoformat(timespec="seconds")
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"\n=== {timestamp} ===\n{formatted}")
    except OSError:
        pass


def load_saved_venvs() -> dict[str, str]:
    if not VENV_CONFIG_FILE.is_file():
        return {}
    try:
        data = json.loads(VENV_CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_venv_for_repo(repo_root: Path, python_exe: Path) -> None:
    data = load_saved_venvs()
    data[str(repo_root.resolve())] = str(python_exe.resolve())
    try:
        VENV_CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def venv_python_path(venv_dir: Path) -> Path | None:
    candidates = [
        venv_dir / "Scripts" / "python.exe",
        venv_dir / "Scripts" / "python",
        venv_dir / "bin" / "python3",
        venv_dir / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


class PyLaghuIDE:
    def __init__(self, root: tk.Tk, initial_repo: Path | None = None) -> None:
        self.root = root
        self.root.title(f"PyLaghu v{__version__} — Lightweight Python IDE")
        self.root.geometry("1380x840")

        self.repo_root: Path | None = None
        self.selected_python: Path = Path(sys.executable).resolve()
        self.open_tabs: dict[Path, dict] = {}
        self.current_path: Path | None = None
        self._search_matches: list[Path] = []
        self._git_history: list[str] = []
        self._git_history_idx: int = -1
        self._console_history: list[str] = []
        self._console_history_idx: int = -1
        self._creating_venv = False
        self._git_busy = False
        self._highlight_after_id: str | None = None
        self._auto_refresh_after_id: str | None = None
        self._repo_snapshot: dict[str, tuple[bool, float]] = {}

        # Non-blocking run-file state (prevents freeze on Streamlit / long-running scripts)
        self._run_file_proc: subprocess.Popen[str] | None = None
        self._run_file_busy = False

        # Stateful session + stepping state
        self._session_proc: subprocess.Popen[str] | None = None
        self._session_python: Path | None = None
        self._session_repo: Path | None = None
        self._step_line: int = 1
        self._step_file: Path | None = None

        # Dot-autocomplete popup state
        self._ac_popup: tk.Toplevel | None = None
        self._ac_listbox: tk.Listbox | None = None
        self._ac_items: list[dict] = []
        self._ac_target_expr: str = ""
        self._ac_import_module: str = ""
        self._ac_prefix: str = ""
        self._ac_dot_index: str = ""
        self._context_target_dir: Path | None = None
        self._context_target_item: Path | None = None

        # In-editor Ctrl+F search state
        self._find_bar: tk.Frame | None = None
        self._find_var = tk.StringVar()
        self._find_matches: list[tuple[str, str]] = []
        self._find_idx: int = -1

        self._build_ui()
        self._update_env_label()
        self._bind_shortcuts()
        self._schedule_auto_refresh()

        if initial_repo and initial_repo.is_dir():
            self.load_repo(initial_repo)

    def _build_ui(self) -> None:
        # 1. Main File & Run Toolbar
        top_bar = tk.Frame(self.root)
        top_bar.pack(fill=tk.X, padx=8, pady=(8, 4))

        self.repo_label = tk.Label(top_bar, text="No project folder open", anchor="w", font=("Segoe UI", 9, "bold"))
        self.repo_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Button(top_bar, text="Open Folder", command=self.open_repo_dialog).pack(side=tk.RIGHT, padx=2)
        tk.Button(top_bar, text="New Project", command=self.create_project_dialog).pack(side=tk.RIGHT, padx=2)
        tk.Button(top_bar, text="Save (Ctrl+S)", command=self.save_current_file).pack(side=tk.RIGHT, padx=2)
        tk.Button(top_bar, text="Save All", command=self.save_all_dirty).pack(side=tk.RIGHT, padx=2)
        self.stop_run_btn = tk.Button(
            top_bar, text="Stop", command=self.stop_running_file, state=tk.DISABLED
        )
        self.stop_run_btn.pack(side=tk.RIGHT, padx=2)
        self.run_file_btn = tk.Button(top_bar, text="Run File (F5)", command=self.run_active_file)
        self.run_file_btn.pack(side=tk.RIGHT, padx=(6, 0))

        # 2. Virtual Environment Toolbar
        env_bar = tk.Frame(self.root)
        env_bar.pack(fill=tk.X, padx=8, pady=(0, 4))

        self.env_label = tk.Label(env_bar, text="", anchor="w", font=("Consolas", 9))
        self.env_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.create_venv_btn = tk.Button(env_bar, text="Create .venv", command=self.create_repo_venv)
        self.create_venv_btn.pack(side=tk.RIGHT, padx=2)
        tk.Button(env_bar, text="Choose Python", command=self.choose_python_dialog).pack(side=tk.RIGHT, padx=2)
        tk.Button(env_bar, text="Select Venv Folder", command=self.choose_venv_folder_dialog).pack(side=tk.RIGHT, padx=2)
        tk.Button(env_bar, text="Detect Venv", command=lambda: self.detect_repo_venv(prefer_saved=False)).pack(
            side=tk.RIGHT, padx=2
        )

        # 3. Execution Toolbar (Cells, Selection, Function, Step, Object Inspector)
        exec_bg = "#bfdbfe"
        exec_btn_bg = "#bfdbfe"
        exec_btn_active_bg = "#eff6ff"
        exec_fg = "#0f172a"

        exec_bar = tk.Frame(self.root, bg=exec_bg, relief=tk.RIDGE, bd=1)
        exec_bar.pack(fill=tk.X, padx=8, pady=(0, 4))

        self.step_status_label = tk.Label(
            exec_bar,
            text="Cursor: Ln 1, Col 0 | Step: 1",
            anchor="w",
            font=("Consolas", 9),
            bg=exec_bg,
            fg=exec_fg,
        )
        self.step_status_label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 4), pady=2)

        exec_buttons = [
            ("Reset Kernel", self.reset_session, 2),
            ("Inspect Obj (Ctrl+I)", self.inspect_symbol_at_cursor, 2),
            ("Run Function", self.run_current_function, 2),
            ("Run Cell & Next (Shift+Enter)", lambda: self.run_current_cell(advance=True), 2),
            ("Run Cell (Ctrl+Enter)", lambda: self.run_current_cell(advance=False), 2),
            ("Run Selection (F9)", self.run_selected_lines, 2),
            ("Step Line (F10)", self.step_next_line, 2),
        ]

        for label, cmd, pad_x in exec_buttons:
            tk.Button(
                exec_bar,
                text=label,
                command=cmd,
                bg=exec_btn_bg,
                fg=exec_fg,
                activebackground=exec_btn_active_bg,
                activeforeground=exec_fg,
                relief=tk.RAISED,
                bd=1,
                padx=6,
                pady=1,
            ).pack(side=tk.RIGHT, padx=pad_x, pady=2)

        # self.step_status_label = tk.Label(exec_bar, text="Cursor: Ln 1, Col 0 | Step: 1", anchor="w", font=("Consolas", 9))
        # self.step_status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # tk.Button(exec_bar, text="Reset Kernel", command=self.reset_session).pack(side=tk.RIGHT, padx=2)
        # tk.Button(exec_bar, text="Inspect Obj (Ctrl+I)", command=self.inspect_symbol_at_cursor).pack(side=tk.RIGHT, padx=2)
        # tk.Button(exec_bar, text="Run Function", command=self.run_current_function).pack(side=tk.RIGHT, padx=2)
        # tk.Button(exec_bar, text="Run Cell & Next (Shift+Enter)", command=lambda: self.run_current_cell(advance=True)).pack(
        #     side=tk.RIGHT, padx=2
        # )
        # tk.Button(exec_bar, text="Run Cell (Ctrl+Enter)", command=lambda: self.run_current_cell(advance=False)).pack(
        #     side=tk.RIGHT, padx=2
        # )
        # tk.Button(exec_bar, text="Run Selection (F9)", command=self.run_selected_lines).pack(side=tk.RIGHT, padx=2)
        # tk.Button(exec_bar, text="Step Line (F10)", command=self.step_next_line).pack(side=tk.RIGHT, padx=2)

        # Main 3-column Layout: Left (Files/Search/Git Console) | Center (Editor + Console) | Right (Variable Explorer & Help)
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        # --- LEFT PANE: Files + Folder Search + Git Console ---
        left_sidebar = tk.Frame(main_pane, width=280)

        tk.Label(left_sidebar, text="Files", anchor="w", font=("Segoe UI", 9, "bold")).pack(fill=tk.X)
        self.tree = ttk.Treeview(left_sidebar, show="tree", height=12)
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._on_tree_right_click)
        self.tree.bind("<Button-2>", self._on_tree_right_click)

        self.files_menu = tk.Menu(self.tree, tearoff=0)
        self.files_menu.add_command(
            label="New File...", command=lambda: self.create_new_file_dialog(self._context_target_dir)
        )
        self.files_menu.add_command(
            label="New Folder...", command=lambda: self.create_new_folder_dialog(self._context_target_dir)
        )
        self.files_menu.add_separator()
        self.files_menu.add_command(
            label="Rename...", command=lambda: self.rename_file_or_folder(self._context_target_item)
        )
        self.files_menu.add_command(
            label="Move To...", command=lambda: self.move_file_or_folder_dialog(self._context_target_item)
        )
        self.files_menu.add_separator()
        self.files_menu.add_command(
            label="Delete", command=lambda: self.delete_file_or_folder(self._context_target_item)
        )

        tk.Label(left_sidebar, text="Find in Files", anchor="w", font=("Segoe UI", 9, "bold")).pack(fill=tk.X, pady=(8, 0))
        search_row = tk.Frame(left_sidebar)
        search_row.pack(fill=tk.X, pady=(2, 2))

        self.search_var = tk.StringVar()
        search_entry = tk.Entry(search_row, textvariable=self.search_var)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        search_entry.bind("<Return>", lambda _e: self.search_in_repo())
        tk.Button(search_row, text="Find", command=self.search_in_repo).pack(side=tk.LEFT, padx=(4, 0))

        self.search_results = tk.Listbox(left_sidebar, height=6, font=("Consolas", 9))
        self.search_results.pack(fill=tk.X, pady=(0, 8))
        self.search_results.bind("<Double-1>", self._on_search_result_double_click)

        tk.Label(left_sidebar, text="Git Console", anchor="w", font=("Segoe UI", 9, "bold")).pack(fill=tk.X)
        git_cmd_row = tk.Frame(left_sidebar)
        git_cmd_row.pack(fill=tk.X, pady=(2, 2))

        self.git_cmd_var = tk.StringVar()
        self.git_cmd_entry = tk.Entry(git_cmd_row, textvariable=self.git_cmd_var, font=("Consolas", 9))
        self.git_cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.git_cmd_entry.bind("<Return>", lambda _e: self.run_git_console_command())
        self.git_cmd_entry.bind("<Up>", self._on_git_cmd_history_up)
        self.git_cmd_entry.bind("<Down>", self._on_git_cmd_history_down)

        self.git_run_btn = tk.Button(git_cmd_row, text="Run", command=self.run_git_console_command)
        self.git_run_btn.pack(side=tk.LEFT, padx=(4, 0))

        main_pane.add(left_sidebar, weight=1)

        # --- CENTER PANE: Multi-tab Editor + Interactive Console ---
        center_pane = ttk.PanedWindow(main_pane, orient=tk.VERTICAL)
        main_pane.add(center_pane, weight=3)

        editor_container = tk.Frame(center_pane)
        self.tab_bar = tk.Frame(editor_container)
        self.tab_bar.pack(fill=tk.X)

        # Ctrl+F Find bar (hidden until toggled)
        self._build_find_bar(editor_container)

        editor_body = tk.Frame(editor_container)
        editor_body.pack(fill=tk.BOTH, expand=True)
        self._editor_body = editor_body

        self.line_numbers = tk.Text(
            editor_body,
            width=5,
            padx=6,
            pady=0,
            font=("Consolas", 11),
            bg="#f1f5f9",
            fg="#64748b",
            bd=0,
            highlightthickness=0,
            state=tk.DISABLED,
            takefocus=0,
            wrap=tk.NONE,
            cursor="arrow",
        )
        self.line_numbers.pack(side=tk.LEFT, fill=tk.Y)

        self.editor = scrolledtext.ScrolledText(
            editor_body,
            font=("Consolas", 11),
            undo=True,
            wrap=tk.NONE,
            yscrollcommand=self._on_editor_yscroll,
        )
        self.line_numbers.configure(yscrollcommand=self._on_line_numbers_yscroll)

        self.editor.tag_configure("sel", background=SELECTION_BG, foreground=SELECTION_FG)
        self.editor.tag_configure("step_highlight", background=STEP_HIGHLIGHT_BG, foreground=STEP_HIGHLIGHT_FG)
        self.editor.tag_configure("cell_highlight", background=CELL_HIGHLIGHT_BG)
        self.editor.tag_configure("find_match", background=FIND_MATCH_BG, foreground=FIND_MATCH_FG)
        self.editor.tag_configure("current_find_match", background="#f97316", foreground="#ffffff")
        self._configure_syntax_tags()
        self.editor.tag_raise("sel")
        self.editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.editor.bind("<<Modified>>", self._on_editor_modified)
        self.editor.bind("<ButtonRelease-1>", self._on_editor_click)
        self.editor.bind("<KeyRelease>", self._on_editor_key_release)
        self.editor.bind("<KeyPress>", self._on_editor_key_press)
        self.editor.bind("<FocusOut>", lambda _e: self.root.after(120, self._check_autocomplete_focus))
        self.editor.bind("<Control-Return>", lambda _e: self._handle_ctrl_enter())
        self.editor.bind("<Shift-Return>", lambda _e: self._handle_shift_enter())
        self.editor.bind("<Control-f>", lambda _e: self.open_find_bar())
        self.editor.bind("<Command-f>", lambda _e: self.open_find_bar())
        self.editor.bind("<Control-slash>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Control-question>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Command-slash>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Tab>", self._handle_tab_key)
        self.editor.bind("<Shift-Tab>", self._handle_shift_tab_key)
        self.editor.bind("<ISO_Left_Tab>", self._handle_shift_tab_key)
        self.editor.bind("<Return>", self._handle_return_key)
        self.editor.bind("<Configure>", lambda _e: self._sync_line_numbers())
        center_pane.add(editor_container, weight=3)

        console_container = tk.Frame(center_pane)
        console_header = tk.Frame(console_container)
        console_header.pack(fill=tk.X)
        tk.Label(console_header, text="Interactive Python Console", anchor="w", font=("Segoe UI", 9, "bold")).pack(
            side=tk.LEFT
        )
        tk.Button(console_header, text="Clear", command=self.clear_output).pack(side=tk.RIGHT)

        self.output = scrolledtext.ScrolledText(
            console_container,
            height=11,
            font=("Consolas", 10),
            state=tk.DISABLED,
        )
        self.output.pack(fill=tk.BOTH, expand=True)

        repl_row = tk.Frame(console_container)
        repl_row.pack(fill=tk.X, pady=(3, 0))
        tk.Label(repl_row, text=">>>", font=("Consolas", 10, "bold")).pack(side=tk.LEFT, padx=(2, 4))
        self.repl_var = tk.StringVar()
        self.repl_entry = tk.Entry(repl_row, textvariable=self.repl_var, font=("Consolas", 10))
        self.repl_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.repl_entry.bind("<Return>", lambda _e: self.run_repl_command())
        self.repl_entry.bind("<Up>", self._on_repl_history_up)
        self.repl_entry.bind("<Down>", self._on_repl_history_down)
        tk.Button(repl_row, text="Eval", command=self.run_repl_command).pack(side=tk.LEFT, padx=(4, 0))

        center_pane.add(console_container, weight=2)

        # --- RIGHT PANE: Variable Explorer + Help/Docstring Inspector ---
        right_notebook = ttk.Notebook(main_pane, width=380)
        main_pane.add(right_notebook, weight=2)

        # Tab 1: Variable Explorer
        var_tab = tk.Frame(right_notebook)
        right_notebook.add(var_tab, text="Variable Explorer")

        exp_top = tk.Frame(var_tab)
        exp_top.pack(fill=tk.X, padx=4, pady=(4, 2))
        tk.Label(exp_top, text="Inspect var / df / expr:", anchor="w").pack(side=tk.LEFT)
        tk.Button(exp_top, text="Refresh", command=self.refresh_session_vars).pack(side=tk.RIGHT)

        exp_input_row = tk.Frame(var_tab)
        exp_input_row.pack(fill=tk.X, padx=4, pady=(0, 4))
        self.explorer_var = tk.StringVar()
        self.explorer_entry = tk.Entry(exp_input_row, textvariable=self.explorer_var, font=("Consolas", 9))
        self.explorer_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.explorer_entry.bind("<Return>", lambda _e: self.inspect_explorer_expr())
        tk.Button(exp_input_row, text="Table", command=self.open_explorer_table_from_input).pack(side=tk.LEFT, padx=(4, 0))
        tk.Button(exp_input_row, text="Print", command=self.inspect_explorer_expr).pack(side=tk.LEFT, padx=(2, 0))

        tree_wrap = tk.Frame(var_tab)
        tree_wrap.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        cols = ("name", "type", "size", "value")
        self.var_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=16)
        self.var_tree.heading("name", text="Name")
        self.var_tree.heading("type", text="Type")
        self.var_tree.heading("size", text="Size")
        self.var_tree.heading("value", text="Value")

        self.var_tree.column("name", width=90, anchor="w")
        self.var_tree.column("type", width=105, anchor="w")
        self.var_tree.column("size", width=75, anchor="w")
        self.var_tree.column("value", width=140, anchor="w")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.var_tree.yview)
        self.var_tree.configure(yscrollcommand=vsb.set)
        self.var_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.var_tree.bind("<Double-1>", self._on_var_tree_double_click)

        tk.Label(
            var_tab,
            text="Tip: Double-click a DataFrame, array, dict, or list to open the Table Viewer.",
            anchor="w",
            font=("Segoe UI", 8),
        ).pack(fill=tk.X, padx=4, pady=(0, 4))

        # Tab 2: Help / Object Inspector
        help_tab = tk.Frame(right_notebook)
        right_notebook.add(help_tab, text="Help / Inspector")

        help_top = tk.Frame(help_tab)
        help_top.pack(fill=tk.X, padx=4, pady=(4, 2))
        self.doc_symbol_var = tk.StringVar()
        doc_entry = tk.Entry(help_top, textvariable=self.doc_symbol_var, font=("Consolas", 9))
        doc_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        doc_entry.bind("<Return>", lambda _e: self.lookup_doc_symbol(self.doc_symbol_var.get()))
        tk.Button(help_top, text="Docs", command=lambda: self.lookup_doc_symbol(self.doc_symbol_var.get())).pack(
            side=tk.LEFT, padx=(4, 0)
        )

        self.help_text = scrolledtext.ScrolledText(help_tab, font=("Consolas", 9), state=tk.DISABLED, wrap=tk.WORD)
        self.help_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self.right_notebook = right_notebook
        self.help_tab = help_tab

        self._sync_line_numbers()

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F5>", lambda _e: self.run_active_file())
        self.root.bind("<F9>", lambda _e: self.run_selected_lines())
        self.root.bind("<F10>", lambda _e: self.step_next_line())
        self.root.bind("<Control-i>", lambda _e: self.inspect_symbol_at_cursor())
        self.root.bind("<Control-s>", lambda _e: self.save_current_file())
        self.root.bind("<Command-s>", lambda _e: self.save_current_file())
        self.root.bind("<Control-f>", lambda _e: self.open_find_bar())
        self.root.bind("<Command-f>", lambda _e: self.open_find_bar())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # --- Line Numbers Gutter ---
    def _on_editor_yscroll(self, first: str, last: str) -> None:
        self.editor.vbar.set(first, last)
        self.line_numbers.yview_moveto(first)

    def _on_line_numbers_yscroll(self, first: str, last: str) -> None:
        self.editor.yview_moveto(first)
        self.line_numbers.yview_moveto(first)

    def _sync_line_numbers(self) -> None:
        if not self.line_numbers.winfo_exists() or not self.editor.winfo_exists():
            return
        total_lines = max(1, int(self.editor.index("end-1c").split(".")[0]))
        width_chars = max(4, len(str(total_lines)) + 2)
        self.line_numbers.configure(width=width_chars, state=tk.NORMAL)
        self.line_numbers.delete("1.0", tk.END)
        self.line_numbers.insert("1.0", "\n".join(str(i) for i in range(1, total_lines + 1)))
        self.line_numbers.configure(state=tk.DISABLED)
        first, _last = self.editor.yview()
        self.line_numbers.yview_moveto(first)

    # --- 4-Space Indentation & Ctrl+/ Comment Toggle ---
    def _handle_tab_key(self, _event=None) -> str:
        self._close_autocomplete()
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            start_line = int(str(sel_ranges[0]).split(".")[0])
            end_line = int(str(sel_ranges[1]).split(".")[0])
            if str(sel_ranges[1]).endswith(".0") and end_line > start_line:
                end_line -= 1
            for ln in range(start_line, end_line + 1):
                self.editor.insert(f"{ln}.0", "    ")
            self._schedule_syntax_highlighting(delay_ms=20)
            self._sync_line_numbers()
            return "break"

        self.editor.insert(tk.INSERT, "    ")
        self._on_cursor_moved()
        self._schedule_syntax_highlighting(delay_ms=20)
        return "break"

    def _handle_shift_tab_key(self, _event=None) -> str:
        self._close_autocomplete()
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            start_line = int(str(sel_ranges[0]).split(".")[0])
            end_line = int(str(sel_ranges[1]).split(".")[0])
            if str(sel_ranges[1]).endswith(".0") and end_line > start_line:
                end_line -= 1
            lines_to_unindent = range(start_line, end_line + 1)
        else:
            lines_to_unindent = [self._get_cursor_line()]

        for ln in lines_to_unindent:
            line_text = self.editor.get(f"{ln}.0", f"{ln}.end")
            remove_count = 0
            while remove_count < 4 and remove_count < len(line_text) and line_text[remove_count] == " ":
                remove_count += 1
            if remove_count > 0:
                self.editor.delete(f"{ln}.0", f"{ln}.{remove_count}")

        self._on_cursor_moved()
        self._schedule_syntax_highlighting(delay_ms=20)
        return "break"

    def _handle_return_key(self, _event=None) -> str:
        if self._ac_popup is not None and self._ac_popup.winfo_exists() and self._ac_listbox is not None:
            return self._accept_autocomplete()

        cur_idx = self.editor.index(tk.INSERT)
        line_no = int(cur_idx.split(".")[0])
        col_no = int(cur_idx.split(".")[1])
        before_cursor = self.editor.get(f"{line_no}.0", f"{line_no}.{col_no}")

        leading_ws_match = re.match(r"^([ \t]*)", before_cursor)
        indent = leading_ws_match.group(1) if leading_ws_match else ""
        stripped_before = before_cursor.rstrip()
        if stripped_before.endswith(":"):
            indent += "    "

        self.editor.insert(tk.INSERT, "\n" + indent)
        self.editor.see(tk.INSERT)
        self._on_cursor_moved()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)
        return "break"

    def toggle_comment_selection(self, _event=None) -> str:
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            start_line = int(str(sel_ranges[0]).split(".")[0])
            end_line = int(str(sel_ranges[1]).split(".")[0])
            if str(sel_ranges[1]).endswith(".0") and end_line > start_line:
                end_line -= 1
        else:
            start_line = end_line = self._get_cursor_line()

        target_lines = [self.editor.get(f"{ln}.0", f"{ln}.end") for ln in range(start_line, end_line + 1)]
        non_blank = [ln_txt for ln_txt in target_lines if ln_txt.strip()]
        all_commented = bool(non_blank) and all(ln_txt.lstrip().startswith("#") for ln_txt in non_blank)

        for ln in range(start_line, end_line + 1):
            line_text = self.editor.get(f"{ln}.0", f"{ln}.end")
            if not line_text.strip():
                continue
            if all_commented:
                m = re.match(r"^([ \t]*)#[ \t]?(.*)$", line_text)
                if m:
                    new_text = m.group(1) + m.group(2)
                    self.editor.delete(f"{ln}.0", f"{ln}.end")
                    self.editor.insert(f"{ln}.0", new_text)
            else:
                m = re.match(r"^([ \t]*)(.*)$", line_text)
                ws = m.group(1) if m else ""
                rest = m.group(2) if m else line_text
                self.editor.delete(f"{ln}.0", f"{ln}.end")
                self.editor.insert(f"{ln}.0", f"{ws}# {rest}")

        self._on_cursor_moved()
        self._schedule_syntax_highlighting(delay_ms=20)
        return "break"

    # --- Ctrl+F In-Editor Search ---
    def _build_find_bar(self, parent: tk.Frame) -> None:
        bar = tk.Frame(parent, relief=tk.GROOVE, bd=1)
        tk.Label(bar, text="Find:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(6, 4))

        entry = tk.Entry(bar, textvariable=self._find_var, font=("Consolas", 10), width=28)
        entry.pack(side=tk.LEFT, padx=(0, 4), pady=3)
        entry.bind("<Return>", lambda _e: self.find_next_match())
        entry.bind("<Escape>", lambda _e: self.close_find_bar())
        self._find_var.trace_add("write", lambda *_args: self._update_find_matches(select_first=True))

        tk.Button(bar, text="Prev", command=self.find_prev_match).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Next", command=self.find_next_match).pack(side=tk.LEFT, padx=2)
        self._find_count_label = tk.Label(bar, text="0 matches", font=("Consolas", 9))
        self._find_count_label.pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="x", command=self.close_find_bar).pack(side=tk.RIGHT, padx=4)

        self._find_bar = bar
        self._find_entry = entry

    def open_find_bar(self) -> None:
        if self._find_bar is None:
            return
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            selected_text = self.editor.get(sel_ranges[0], sel_ranges[1])
            if selected_text and "\n" not in selected_text:
                self._find_var.set(selected_text)
        if not self._find_bar.winfo_manager():
            # self._find_bar.pack(fill=tk.X, before=self.tab_bar.master.winfo_children()[1])
            self._find_bar.pack(fill=tk.X, before=self._editor_body)
        self._find_entry.focus_set()
        self._find_entry.select_range(0, tk.END)
        self._update_find_matches(select_first=True)

    def close_find_bar(self) -> None:
        self.editor.tag_remove("find_match", "1.0", tk.END)
        self.editor.tag_remove("current_find_match", "1.0", tk.END)
        self._find_matches = []
        self._find_idx = -1
        if self._find_bar is not None and self._find_bar.winfo_manager():
            self._find_bar.pack_forget()
        self.editor.focus_set()

    def _update_find_matches(self, select_first: bool = False) -> None:
        self.editor.tag_remove("find_match", "1.0", tk.END)
        self.editor.tag_remove("current_find_match", "1.0", tk.END)
        self._find_matches = []
        self._find_idx = -1

        query = self._find_var.get()
        if not query:
            self._find_count_label.config(text="0 matches")
            return

        start = "1.0"
        while True:
            pos = self.editor.search(query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f"{pos}+{len(query)}c"
            self.editor.tag_add("find_match", pos, end)
            self._find_matches.append((pos, end))
            start = end

        self.editor.tag_raise("find_match")
        self.editor.tag_raise("sel")
        total = len(self._find_matches)
        if total == 0:
            self._find_count_label.config(text="0 matches")
            return

        if select_first:
            self._find_idx = 0
            self._focus_find_match(0)
        else:
            self._find_count_label.config(text=f"{total} matches")

    # def _focus_find_match(self, idx: int) -> None:
    #     if not self._find_matches:
    #         return
    #     idx %= len(self._find_matches)
    #     self._find_idx = idx
    #     start, end = self._find_matches[idx]
    #     self.editor.tag_remove("sel", "1.0", tk.END)
    #     self.editor.tag_add("sel", start, end)
    #     self.editor.mark_set(tk.INSERT, end)
    #     self.editor.see(start)
    #     self._find_count_label.config(text=f"{idx + 1} of {len(self._find_matches)}")
    #     self._on_cursor_moved()
    
    def _focus_find_match(self, idx: int) -> None:
        if not self._find_matches:
            return
        idx %= len(self._find_matches)
        self._find_idx = idx
        start, end = self._find_matches[idx]
    
        self.editor.tag_remove("current_find_match", "1.0", tk.END)
        self.editor.tag_add("current_find_match", start, end)
        self.editor.tag_raise("find_match")
        self.editor.tag_raise("current_find_match")
        self.editor.tag_raise("sel")
    
        self.editor.mark_set(tk.INSERT, end)
        self.editor.see(start)
        self._find_count_label.config(text=f"{idx + 1} of {len(self._find_matches)}")
        self._on_cursor_moved()

    def find_next_match(self) -> None:
        if not self._find_matches:
            self._update_find_matches(select_first=True)
            return
        self._focus_find_match(self._find_idx + 1)

    def find_prev_match(self) -> None:
        if not self._find_matches:
            self._update_find_matches(select_first=True)
            return
        self._focus_find_match(self._find_idx - 1)

    # --- Files Tab Right-Click Menu: New File, New Folder, Rename, Move & Delete ---
    def _resolve_dir_from_item(self, item_id: str) -> Path | None:
        if not self.repo_root or not item_id:
            return self.repo_root
        values = self.tree.item(item_id, "values")
        if values:
            candidate = Path(values[0])
            if candidate.is_dir():
                return candidate
            if candidate.is_file():
                return candidate.parent
        return self.repo_root

    def _resolve_path_from_item(self, item_id: str) -> Path | None:
        if not self.repo_root or not item_id:
            return None
        values = self.tree.item(item_id, "values")
        if values:
            return Path(values[0]).resolve()
        return None

    def _on_tree_right_click(self, event: tk.Event) -> None:
        if not self.repo_root:
            return
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self._context_target_dir = self._resolve_dir_from_item(row_id)
            self._context_target_item = self._resolve_path_from_item(row_id)
        else:
            self._context_target_dir = self.repo_root
            self._context_target_item = None

        has_item = bool(self._context_target_item)
        item_state = tk.NORMAL if has_item else tk.DISABLED
        self.files_menu.entryconfigure("Rename...", state=item_state)
        self.files_menu.entryconfigure("Move To...", state=item_state)
        self.files_menu.entryconfigure("Delete", state=item_state)
        try:
            self.files_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.files_menu.grab_release()

    def _remap_open_tabs(self, old_root: Path, new_root: Path) -> None:
        old_resolved = old_root.resolve()
        new_resolved = new_root.resolve()
        updated_tabs: dict[Path, dict] = {}
        new_current = self.current_path

        for tab_path, state in self.open_tabs.items():
            tab_resolved = tab_path.resolve()
            if tab_resolved == old_resolved:
                mapped = new_resolved
            elif tab_resolved.is_relative_to(old_resolved):
                mapped = new_resolved / tab_resolved.relative_to(old_resolved)
            else:
                mapped = tab_path

            updated_tabs[mapped] = state
            if self.current_path and tab_path.resolve() == self.current_path.resolve():
                new_current = mapped

        self.open_tabs = updated_tabs
        self.current_path = new_current
        if self._step_file:
            step_resolved = self._step_file.resolve()
            if step_resolved == old_resolved:
                self._step_file = new_resolved
            elif step_resolved.is_relative_to(old_resolved):
                self._step_file = new_resolved / step_resolved.relative_to(old_resolved)
        self._render_tabs()

    def rename_file_or_folder(self, target_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        target = target_override
        if target is None:
            sel = self.tree.selection()
            if sel:
                target = self._resolve_path_from_item(sel[0])
        if target is None:
            return

        target_resolved = target.resolve()
        repo_resolved = self.repo_root.resolve()
        if target_resolved == repo_resolved:
            messagebox.showwarning("Cannot Rename Root", "You cannot rename the open project root folder.")
            return

        new_name = simpledialog.askstring(
            "Rename",
            f"Enter new name for '{target_resolved.name}':",
            initialvalue=target_resolved.name,
            parent=self.root,
        )
        if not new_name:
            return

        cleaned = new_name.strip().replace("\\", "/")
        if not cleaned or "/" in cleaned:
            messagebox.showwarning("Invalid Name", "Enter a single file or folder name (no slashes).")
            return

        dest_path = (target_resolved.parent / cleaned).resolve()
        if dest_path == target_resolved:
            return

        if dest_path.exists():
            messagebox.showwarning("Already Exists", f"'{cleaned}' already exists in '{target_resolved.parent.name}'.")
            return

        try:
            target_resolved.rename(dest_path)
        except OSError as exc:
            messagebox.showerror("Rename Error", f"Could not rename '{target_resolved.name}':\n{exc}")
            return

        self._remap_open_tabs(target_resolved, dest_path)
        self._refresh_repo_tree(force_snapshot=True)

    def _collect_project_folders(self) -> list[Path]:
        if not self.repo_root:
            return []
        folders: list[Path] = [self.repo_root.resolve()]
        for root_dir, dirs, _files in os.walk(self.repo_root):
            dirs[:] = sorted([d for d in dirs if d not in SKIP_DIRS])
            for d in dirs:
                folders.append((Path(root_dir) / d).resolve())
        return folders

    def move_file_or_folder_dialog(self, target_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        target = target_override
        if target is None:
            sel = self.tree.selection()
            if sel:
                target = self._resolve_path_from_item(sel[0])
        if target is None:
            return

        target_resolved = target.resolve()
        repo_resolved = self.repo_root.resolve()
        if target_resolved == repo_resolved:
            messagebox.showwarning("Cannot Move Root", "You cannot move the open project root folder.")
            return

        candidate_folders = [
            f for f in self._collect_project_folders()
            if f != target_resolved.parent and f != target_resolved and not f.is_relative_to(target_resolved)
        ]

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Move '{target_resolved.name}'")
        dlg.geometry("420x320")
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(
            dlg,
            text=f"Select destination folder for '{target_resolved.relative_to(repo_resolved)}':",
            anchor="w",
            wraplength=390,
        ).pack(fill=tk.X, padx=10, pady=(10, 6))

        lb = tk.Listbox(dlg, font=("Consolas", 9))
        lb.pack(fill=tk.BOTH, expand=True, padx=10)

        for folder in candidate_folders:
            rel = "." if folder == repo_resolved else str(folder.relative_to(repo_resolved))
            lb.insert(tk.END, f"{rel}/")

        if lb.size() > 0:
            lb.selection_set(0)

        chosen_dest: list[Path | None] = [None]

        def confirm_move() -> None:
            sel = lb.curselection()
            if sel:
                chosen_dest[0] = candidate_folders[sel[0]]
            dlg.destroy()

        btn_row = tk.Frame(dlg)
        btn_row.pack(fill=tk.X, padx=10, pady=10)
        tk.Button(btn_row, text="Cancel", command=dlg.destroy).pack(side=tk.RIGHT, padx=4)
        tk.Button(btn_row, text="Move", command=confirm_move).pack(side=tk.RIGHT, padx=4)

        self.root.wait_window(dlg)
        dest_folder = chosen_dest[0]
        if dest_folder is None:
            return

        dest_path = (dest_folder / target_resolved.name).resolve()
        if dest_path.exists():
            messagebox.showwarning("Destination Exists", f"'{target_resolved.name}' already exists in target folder.")
            return

        try:
            shutil.move(str(target_resolved), str(dest_path))
        except OSError as exc:
            messagebox.showerror("Move Error", f"Could not move '{target_resolved.name}':\n{exc}")
            return

        self._remap_open_tabs(target_resolved, dest_path)
        self._refresh_repo_tree(force_snapshot=True)

    # --- Auto-Refresh Files (External + Internal) ---
    def _build_repo_snapshot(self) -> dict[str, tuple[bool, float]]:
        snap: dict[str, tuple[bool, float]] = {}
        if not self.repo_root or not self.repo_root.is_dir():
            return snap
        for root_dir, dirs, files in os.walk(self.repo_root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in [*dirs, *files]:
                full = Path(root_dir) / name
                try:
                    st = full.stat()
                    rel = str(full.relative_to(self.repo_root))
                    snap[rel] = (full.is_dir(), st.st_mtime)
                except OSError:
                    continue
        return snap

    def _refresh_repo_tree(self, force_snapshot: bool = False) -> None:
        if not self.repo_root or not self.repo_root.is_dir():
            return
        selected_paths = {
            str(Path(self.tree.item(item, "values")[0]).resolve())
            for item in self.tree.selection()
            if self.tree.item(item, "values")
        }
        self._populate_tree("", self.repo_root)
        if selected_paths:
            self._restore_tree_selection("", selected_paths)
        if force_snapshot:
            self._repo_snapshot = self._build_repo_snapshot()

    def _restore_tree_selection(self, parent_id: str, target_paths: set[str]) -> None:
        for child in self.tree.get_children(parent_id):
            vals = self.tree.item(child, "values")
            if vals and str(Path(vals[0]).resolve()) in target_paths:
                self.tree.selection_add(child)
            self._restore_tree_selection(child, target_paths)

    def _poll_repo_changes(self) -> None:
        try:
            if self.repo_root and self.repo_root.is_dir():
                current_snap = self._build_repo_snapshot()
                if current_snap != self._repo_snapshot:
                    self._repo_snapshot = current_snap
                    self._refresh_repo_tree(force_snapshot=False)
                    self._reconcile_open_tabs_with_disk()
        finally:
            self._schedule_auto_refresh()

    def _reconcile_open_tabs_with_disk(self) -> None:
        removed: list[Path] = []
        self._sync_current_buffer()
        for tab_path, state in list(self.open_tabs.items()):
            if not tab_path.exists():
                removed.append(tab_path)
                continue
            if not state["dirty"] and tab_path.is_file():
                try:
                    disk_text = tab_path.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                if disk_text != state["content"]:
                    state["content"] = disk_text
                    if tab_path == self.current_path:
                        cur = self.editor.index(tk.INSERT)
                        self.editor.delete("1.0", tk.END)
                        self.editor.insert("1.0", disk_text)
                        self.editor.edit_modified(False)
                        try:
                            self.editor.mark_set(tk.INSERT, cur)
                        except tk.TclError:
                            pass
                        self._sync_line_numbers()
                        self._apply_syntax_highlighting()

        for rpath in removed:
            if not self.open_tabs[rpath]["dirty"]:
                del self.open_tabs[rpath]
                if self.current_path == rpath:
                    self.current_path = next(iter(self.open_tabs), None)
                    self.editor.delete("1.0", tk.END)
                    if self.current_path:
                        self.editor.insert("1.0", self.open_tabs[self.current_path]["content"])
                        self.editor.edit_modified(False)
                        self._apply_syntax_highlighting()
                    self._sync_line_numbers()
                self._render_tabs()

    def _schedule_auto_refresh(self, delay_ms: int = 1500) -> None:
        if self._auto_refresh_after_id is not None:
            try:
                self.root.after_cancel(self._auto_refresh_after_id)
            except Exception:
                pass
        self._auto_refresh_after_id = self.root.after(delay_ms, self._poll_repo_changes)

    def _close_tabs_under_path(self, target: Path) -> None:
        target_resolved = target.resolve()
        to_close: list[Path] = []
        for tab_path in list(self.open_tabs.keys()):
            tab_resolved = tab_path.resolve()
            if tab_resolved == target_resolved or tab_resolved.is_relative_to(target_resolved):
                to_close.append(tab_path)

        for tab_path in to_close:
            if tab_path == self.current_path:
                self._close_autocomplete()
            del self.open_tabs[tab_path]
            if self.current_path == tab_path:
                self.current_path = next(iter(self.open_tabs), None)
                self.editor.delete("1.0", tk.END)
                if self.current_path:
                    self.editor.insert("1.0", self.open_tabs[self.current_path]["content"])
                    self.editor.edit_modified(False)
                    self._apply_syntax_highlighting()
                else:
                    self._step_line = 1
                    self._step_file = None
                    self._highlight_step_line(None)
                    self._highlight_active_cell()
                self._sync_line_numbers()

        if to_close:
            self._render_tabs()

    def delete_file_or_folder(self, target_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        target = target_override
        if target is None:
            sel = self.tree.selection()
            if sel:
                target = self._resolve_path_from_item(sel[0])
        if target is None:
            return

        target_resolved = target.resolve()
        repo_resolved = self.repo_root.resolve()
        if target_resolved == repo_resolved:
            messagebox.showwarning("Cannot Delete Root", "You cannot delete the open project root folder.")
            return

        try:
            target_resolved.relative_to(repo_resolved)
        except ValueError:
            messagebox.showwarning("Outside Project", "Can only delete items inside the open project folder.")
            return

        if not target_resolved.exists():
            self._refresh_repo_tree(force_snapshot=True)
            return

        rel_display = target_resolved.relative_to(repo_resolved)
        if target_resolved.is_dir():
            confirmed = messagebox.askyesno(
                "Delete Folder",
                f"Are you sure you want to delete the folder '{rel_display}' and all of its contents?",
                icon=messagebox.WARNING,
            )
            if not confirmed:
                return
            try:
                shutil.rmtree(target_resolved)
            except OSError as exc:
                messagebox.showerror("Delete Error", f"Could not delete folder '{rel_display}':\n{exc}")
                return
        else:
            confirmed = messagebox.askyesno(
                "Delete File",
                f"Are you sure you want to delete '{rel_display}'?",
                icon=messagebox.WARNING,
            )
            if not confirmed:
                return
            try:
                target_resolved.unlink()
            except OSError as exc:
                messagebox.showerror("Delete Error", f"Could not delete file '{rel_display}':\n{exc}")
                return

        self._close_tabs_under_path(target_resolved)
        self._refresh_repo_tree(force_snapshot=True)

    def create_new_folder_dialog(self, base_dir_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        base_dir = base_dir_override or self.repo_root
        raw_name = simpledialog.askstring(
            "New Folder",
            "Enter folder name (e.g., exercises or week1/lab1):",
            initialvalue="new_folder",
            parent=self.root,
        )
        if not raw_name:
            return

        cleaned = raw_name.strip().replace("\\", "/")
        if not cleaned:
            return

        rel_path = Path(cleaned)
        if rel_path.is_absolute():
            messagebox.showwarning("Invalid Name", "Enter a folder name or relative path inside the project folder.")
            return

        target_folder = (base_dir / rel_path).resolve()
        try:
            target_folder.relative_to(self.repo_root.resolve())
        except ValueError:
            messagebox.showwarning("Outside Project", "New folders must stay inside the open project folder.")
            return

        if target_folder.exists():
            if target_folder.is_dir():
                messagebox.showinfo("Folder Exists", f"'{rel_path}' already exists.")
            else:
                messagebox.showwarning("File Exists", f"A file named '{rel_path}' already exists.")
            return

        try:
            target_folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Create Folder Error", f"Could not create '{rel_path}':\n{exc}")
            return

        self._refresh_repo_tree(force_snapshot=True)

    def create_new_file_dialog(self, base_dir_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        base_dir = base_dir_override or self.repo_root
        raw_name = simpledialog.askstring(
            "New File",
            "Enter file name (e.g., hello or hello.py, notes.md, data.csv):",
            initialvalue="untitled.py",
            parent=self.root,
        )
        if not raw_name:
            return

        cleaned = raw_name.strip().replace("\\", "/")
        if not cleaned:
            return

        rel_path = Path(cleaned)
        if rel_path.is_absolute():
            messagebox.showwarning("Invalid Name", "Enter a file name or relative path inside the project folder.")
            return

        if not rel_path.suffix:
            rel_path = rel_path.with_suffix(".py")

        target_file = (base_dir / rel_path).resolve()
        try:
            target_file.relative_to(self.repo_root.resolve())
        except ValueError:
            messagebox.showwarning("Outside Project", "New files must stay inside the open project folder.")
            return

        if target_file.exists():
            if target_file.is_dir():
                messagebox.showwarning("Already a Folder", f"'{rel_path}' is already a folder.")
                return
            choice = messagebox.askyesno(
                "File Exists",
                f"'{rel_path}' already exists. Open it in a tab?",
            )
            if choice:
                self.open_file_in_tab(target_file)
            return

        try:
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_text("", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Create File Error", f"Could not create '{rel_path}':\n{exc}")
            return

        self._refresh_repo_tree(force_snapshot=True)
        self.open_file_in_tab(target_file)
        self.editor.focus_set()

    # --- Automatic Syntax Highlighting + Red Underline for Syntax / Missing Variables ---
    def _configure_syntax_tags(self) -> None:
        self.editor.tag_configure("syn_keyword", foreground=SYNTAX_COLORS["keyword"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_class", foreground=SYNTAX_COLORS["class_name"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_func", foreground=SYNTAX_COLORS["func_name"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_lib", foreground=SYNTAX_COLORS["imported_lib"])
        self.editor.tag_configure("syn_string", foreground=SYNTAX_COLORS["string"])
        self.editor.tag_configure("syn_comment", foreground=SYNTAX_COLORS["comment"], font=("Consolas", 11, "italic"))
        self.editor.tag_configure("syn_var", foreground=SYNTAX_COLORS["variable"])
        self.editor.tag_configure("syn_error", foreground=SYNTAX_COLORS["error"], underline=True)

    def _find_undefined_and_syntax_spans(self, source: str, lines: list[str]) -> list[tuple[int, int, int]]:
        """Returns list of (line_idx_1based, start_col, end_col) for syntax/undefined-variable errors."""
        spans: list[tuple[int, int, int]] = []
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            err_line = exc.lineno if exc.lineno and 1 <= exc.lineno <= len(lines) else 1
            line_txt = lines[err_line - 1] if lines else ""
            col = max(0, (exc.offset or 1) - 1)
            end_col = max(col + 1, min(len(line_txt), col + (exc.end_offset - exc.offset if exc.end_offset and exc.offset else 1)))
            if not line_txt:
                spans.append((err_line, 0, 1))
            else:
                spans.append((err_line, min(col, len(line_txt)), min(max(col + 1, end_col), len(line_txt))))
            return spans

        known_names: set[str] = set(BUILTIN_NAMES) | set(PYTHON_KEYWORDS)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                known_names.add(node.name)
                for arg in (
                    node.args.posonlyargs
                    + node.args.args
                    + node.args.kwonlyargs
                    + ([node.args.vararg] if node.args.vararg else [])
                    + ([node.args.kwarg] if node.args.kwarg else [])
                ):
                    known_names.add(arg.arg)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    known_names.add(alias.asname or alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name != "*":
                        known_names.add(alias.asname or alias.name)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                known_names.add(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                known_names.add(node.id)
            elif isinstance(node, (ast.comprehension,)):
                for sub in ast.walk(node.target):
                    if isinstance(sub, ast.Name):
                        known_names.add(sub.id)

        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in known_names:
                    ln = getattr(node, "lineno", None)
                    col = getattr(node, "col_offset", None)
                    end_col = getattr(node, "end_col_offset", None)
                    if ln and col is not None and 1 <= ln <= len(lines):
                        line_txt = lines[ln - 1]
                        s_col = max(0, min(col, len(line_txt)))
                        e_col = max(s_col + 1, min(end_col or (s_col + len(node.id)), len(line_txt)))
                        spans.append((ln, s_col, e_col))

        return spans

    def _schedule_syntax_highlighting(self, delay_ms: int = 80) -> None:
        if self._highlight_after_id is not None:
            try:
                self.root.after_cancel(self._highlight_after_id)
            except Exception:
                pass
        self._highlight_after_id = self.root.after(delay_ms, self._apply_syntax_highlighting)

    def _apply_syntax_highlighting(self) -> None:
        self._highlight_after_id = None
        if not self.editor.winfo_exists():
            return

        for tag in ("syn_keyword", "syn_class", "syn_func", "syn_lib", "syn_string", "syn_comment", "syn_var", "syn_error"):
            self.editor.tag_remove(tag, "1.0", tk.END)

        source = self.editor.get("1.0", "end-1c")
        if not source:
            self.editor.tag_raise("sel")
            return

        imports = self._extract_imports_from_source(source)
        imported_roots = set(imports.keys())
        for mod_path in imports.values():
            for part in mod_path.split("."):
                if part and part.isidentifier():
                    imported_roots.add(part)

        defined_funcs: set[str] = set()
        defined_classes: set[str] = set()
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defined_funcs.add(node.name)
                elif isinstance(node, ast.ClassDef):
                    defined_classes.add(node.name)
        except SyntaxError:
            pass

        lines = source.splitlines()
        in_triple_single = False
        in_triple_double = False

        for line_idx, line in enumerate(lines, start=1):
            length = len(line)
            i = 0

            while i < length:
                if in_triple_single:
                    end_pos = line.find("'''", i)
                    if end_pos == -1:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{length}")
                        i = length
                    else:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{end_pos + 3}")
                        in_triple_single = False
                        i = end_pos + 3
                    continue

                if in_triple_double:
                    end_pos = line.find('"""', i)
                    if end_pos == -1:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{length}")
                        i = length
                    else:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{end_pos + 3}")
                        in_triple_double = False
                        i = end_pos + 3
                    continue

                ch = line[i]

                if ch == "#":
                    self.editor.tag_add("syn_comment", f"{line_idx}.{i}", f"{line_idx}.{length}")
                    break

                if line.startswith("'''", i):
                    end_pos = line.find("'''", i + 3)
                    if end_pos == -1:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{length}")
                        in_triple_single = True
                        i = length
                    else:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{end_pos + 3}")
                        i = end_pos + 3
                    continue

                if line.startswith('"""', i):
                    end_pos = line.find('"""', i + 3)
                    if end_pos == -1:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{length}")
                        in_triple_double = True
                        i = length
                    else:
                        self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{end_pos + 3}")
                        i = end_pos + 3
                    continue

                if ch in {"'", '"'}:
                    quote = ch
                    j = i + 1
                    while j < length:
                        if line[j] == "\\" and j + 1 < length:
                            j += 2
                            continue
                        if line[j] == quote:
                            j += 1
                            break
                        j += 1
                    self.editor.tag_add("syn_string", f"{line_idx}.{i}", f"{line_idx}.{j}")
                    i = j
                    continue

                if ch.isalpha() or ch == "_":
                    j = i + 1
                    while j < length and (line[j].isalnum() or line[j] == "_"):
                        j += 1
                    token = line[i:j]

                    prefix_before = line[:i].lstrip()
                    is_after_def = bool(re.search(r"(?:async\s+)?def\s+$", line[:i]))
                    is_after_class = bool(re.search(r"class\s+$", line[:i]))

                    if is_after_def:
                        self.editor.tag_add("syn_func", f"{line_idx}.{i}", f"{line_idx}.{j}")
                        defined_funcs.add(token)
                    elif is_after_class:
                        self.editor.tag_add("syn_class", f"{line_idx}.{i}", f"{line_idx}.{j}")
                        defined_classes.add(token)
                    elif token in PYTHON_KEYWORDS:
                        self.editor.tag_add("syn_keyword", f"{line_idx}.{i}", f"{line_idx}.{j}")
                    elif token in imported_roots or prefix_before.startswith(("import ", "from ")):
                        self.editor.tag_add("syn_lib", f"{line_idx}.{i}", f"{line_idx}.{j}")
                    elif token in defined_classes:
                        self.editor.tag_add("syn_class", f"{line_idx}.{i}", f"{line_idx}.{j}")
                    elif token in defined_funcs:
                        self.editor.tag_add("syn_func", f"{line_idx}.{i}", f"{line_idx}.{j}")
                    else:
                        k = j
                        while k < length and line[k].isspace():
                            k += 1
                        if k < length and line[k] == "(":
                            self.editor.tag_add("syn_func", f"{line_idx}.{i}", f"{line_idx}.{j}")
                        else:
                            self.editor.tag_add("syn_var", f"{line_idx}.{i}", f"{line_idx}.{j}")

                    i = j
                    continue

                i += 1

        # Highlight syntax errors and missing/undefined variables with red underline
        if self.current_path is None or self.current_path.suffix == ".py":
            for err_ln, s_col, e_col in self._find_undefined_and_syntax_spans(source, lines):
                self.editor.tag_add("syn_error", f"{err_ln}.{s_col}", f"{err_ln}.{e_col}")

        self.editor.tag_raise("syn_error")
        self._highlight_active_cell()
        if self._step_file == self.current_path and self._step_line >= 1:
            total_lines = int(self.editor.index("end-1c").split(".")[0])
            if 1 <= self._step_line <= total_lines:
                self.editor.tag_add("step_highlight", f"{self._step_line}.0", f"{self._step_line}.end")
        self.editor.tag_raise("sel")

    # --- Dot-Autocomplete After Import ---
    def _extract_imports_from_source(self, source: str) -> dict[str, str]:
        mapping: dict[str, str] = {}
        try:
            tree = ast.parse(source)
        except SyntaxError:
            for line in source.splitlines():
                m1 = re.match(r"^\s*import\s+([A-Za-z_][\w.]*)(?:\s+as\s+([A-Za-z_]\w*))?", line)
                if m1:
                    mod_path = m1.group(1)
                    alias = m1.group(2) or mod_path.split(".")[0]
                    mapping[alias] = mod_path
                    continue
                m2 = re.match(r"^\s*from\s+([A-Za-z_][\w.]*)\s+import\s+(.+)$", line)
                if m2:
                    base_mod = m2.group(1)
                    for part in m2.group(2).split(","):
                        part = part.strip().strip("()")
                        if not part:
                            continue
                        sub_m = re.match(r"^([A-Za-z_]\w*)(?:\s+as\s+([A-Za-z_]\w*))?$", part)
                        if sub_m:
                            orig = sub_m.group(1)
                            alias = sub_m.group(2) or orig
                            mapping[alias] = f"{base_mod}.{orig}"
            return mapping

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    local_name = alias.asname or alias.name.split(".")[0]
                    mapping[local_name] = alias.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                prefix = ("." * node.level) + node.module
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    local_name = alias.asname or alias.name
                    mapping[local_name] = f"{prefix}.{alias.name}" if not node.level else alias.name
        return mapping

    def _get_dot_context(self) -> tuple[str, str, str, str] | None:
        line_no = self._get_cursor_line()
        col_no = int(self.editor.index(tk.INSERT).split(".")[1])
        line_text = self.editor.get(f"{line_no}.0", f"{line_no}.{col_no}")
        if not line_text:
            return None

        match = re.search(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\.([A-Za-z_]\w*)?$", line_text)
        if not match:
            return None

        chain = match.group(1)
        prefix = match.group(2) or ""
        parts = chain.split(".")
        root_name = parts[0]

        source = self.editor.get("1.0", "end-1c")
        imports = self._extract_imports_from_source(source)

        import_hint = ""
        if root_name in imports:
            imported_target = imports[root_name]
            import_hint = ".".join([imported_target, *parts[1:]]) if len(parts) > 1 else imported_target

        dot_col = col_no - len(prefix) - 1
        dot_index = f"{line_no}.{max(dot_col, 0)}"
        return chain, import_hint, prefix, dot_index

    def _close_autocomplete(self) -> None:
        if self._ac_popup is not None:
            try:
                self._ac_popup.destroy()
            except Exception:
                pass
        self._ac_popup = None
        self._ac_listbox = None
        self._ac_items = []
        self._ac_target_expr = ""
        self._ac_import_module = ""
        self._ac_prefix = ""
        self._ac_dot_index = ""

    def _check_autocomplete_focus(self) -> None:
        focused = self.root.focus_get()
        if focused is None:
            self._close_autocomplete()
            return
        if self._ac_popup is not None and (focused == self._ac_popup or focused == self._ac_listbox):
            return
        if focused != self.editor:
            self._close_autocomplete()

    def _show_autocomplete_for_dot(self) -> None:
        ctx = self._get_dot_context()
        if ctx is None:
            self._close_autocomplete()
            return

        target_expr, import_hint, prefix, dot_index = ctx
        self._ac_target_expr = target_expr
        self._ac_import_module = import_hint
        self._ac_prefix = prefix
        self._ac_dot_index = dot_index

        res = self._send_session_msg(
            {
                "cmd": "complete",
                "target": target_expr,
                "import_module": import_hint,
                "prefix": prefix,
                "include_private": prefix.startswith("_"),
            },
            timeout=5.0,
        )
        items = res.get("items", []) if res.get("ok") else []
        if not items:
            self._close_autocomplete()
            return

        self._ac_items = items
        bbox = self.editor.bbox(f"{dot_index}+1c")
        if not bbox:
            bbox = self.editor.bbox(tk.INSERT)
        if not bbox:
            return

        x_rel, y_rel, _w, h = bbox
        x_abs = self.editor.winfo_rootx() + x_rel
        y_abs = self.editor.winfo_rooty() + y_rel + h + 2

        if self._ac_popup is None or not self._ac_popup.winfo_exists():
            popup = tk.Toplevel(self.root)
            popup.wm_overrideredirect(True)
            popup.attributes("-topmost", True)

            lb = tk.Listbox(
                popup,
                font=("Consolas", 10),
                height=min(10, len(items)),
                width=36,
                exportselection=False,
            )
            lb.pack(fill=tk.BOTH, expand=True)
            lb.bind("<Double-1>", lambda _e: self._accept_autocomplete())
            lb.bind("<Return>", lambda _e: self._accept_autocomplete())
            lb.bind("<Tab>", lambda _e: self._accept_autocomplete())
            lb.bind("<Escape>", lambda _e: (self._close_autocomplete(), "break"))

            self._ac_popup = popup
            self._ac_listbox = lb
        else:
            self._ac_listbox.configure(height=min(10, len(items)))

        self._ac_listbox.delete(0, tk.END)
        for item in items:
            tag_label = f"{item['name']}{item.get('suffix', '')}   [{item.get('kind', 'attr')}]"
            self._ac_listbox.insert(tk.END, tag_label)
        self._ac_listbox.selection_clear(0, tk.END)
        self._ac_listbox.selection_set(0)
        self._ac_listbox.activate(0)

        self._ac_popup.geometry(f"+{x_abs}+{y_abs}")

    def _accept_autocomplete(self) -> str:
        if self._ac_listbox is None or not self._ac_items:
            self._close_autocomplete()
            return "break"

        sel = self._ac_listbox.curselection()
        idx = sel[0] if sel else 0
        if idx >= len(self._ac_items):
            self._close_autocomplete()
            return "break"

        chosen_name = self._ac_items[idx]["name"]
        insert_start = f"{self._ac_dot_index}+1c"
        cursor_now = self.editor.index(tk.INSERT)
        self.editor.delete(insert_start, cursor_now)
        self.editor.insert(insert_start, chosen_name)
        self._close_autocomplete()
        self._on_cursor_moved()
        self._schedule_syntax_highlighting(delay_ms=10)
        return "break"

    def _on_editor_key_press(self, event: tk.Event) -> str | None:
        if self._ac_popup is not None and self._ac_popup.winfo_exists() and self._ac_listbox is not None:
            if event.keysym == "Escape":
                self._close_autocomplete()
                return "break"
            if event.keysym == "Down":
                cur = self._ac_listbox.curselection()
                nxt = ((cur[0] + 1) if cur else 0) % len(self._ac_items)
                self._ac_listbox.selection_clear(0, tk.END)
                self._ac_listbox.selection_set(nxt)
                self._ac_listbox.see(nxt)
                return "break"
            if event.keysym == "Up":
                cur = self._ac_listbox.curselection()
                prv = ((cur[0] - 1) if cur else 0) % len(self._ac_items)
                self._ac_listbox.selection_clear(0, tk.END)
                self._ac_listbox.selection_set(prv)
                self._ac_listbox.see(prv)
                return "break"
            if event.keysym in {"Return", "KP_Enter", "Tab"}:
                return self._accept_autocomplete()
        return None

    def _on_editor_key_release(self, event: tk.Event) -> None:
        self._on_cursor_moved()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting()
        if event.char == ".":
            self._show_autocomplete_for_dot()
        elif self._ac_popup is not None and self._ac_popup.winfo_exists():
            if event.keysym in {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"}:
                return
            if event.keysym in {"space", "parenleft", "parenright", "bracketleft", "bracketright", "comma", "colon", "equal"}:
                self._close_autocomplete()
                return
            self._show_autocomplete_for_dot()

    def _on_editor_click(self, _event=None) -> None:
        self._close_autocomplete()
        self._on_cursor_moved()

    def _handle_ctrl_enter(self) -> str:
        self._close_autocomplete()
        self.run_current_cell(advance=False)
        return "break"

    def _handle_shift_enter(self) -> str:
        self._close_autocomplete()
        self.run_current_cell(advance=True)
        return "break"

    def _get_cursor_line(self) -> int:
        idx = self.editor.index(tk.INSERT)
        return int(idx.split(".")[0])

    def _highlight_step_line(self, line_no: int | None) -> None:
        self.editor.tag_remove("step_highlight", "1.0", tk.END)
        if line_no is not None and line_no >= 1:
            total_lines = int(self.editor.index("end-1c").split(".")[0])
            if 1 <= line_no <= total_lines:
                start = f"{line_no}.0"
                end = f"{line_no}.end"
                self.editor.tag_add("step_highlight", start, end)
                self.editor.see(start)
        self.editor.tag_raise("sel")
        self._update_cursor_status()

    def _update_cursor_status(self) -> None:
        pos = self.editor.index(tk.INSERT)
        ln, col = pos.split(".")
        self.step_status_label.config(text=f"Cursor: Ln {ln}, Col {col} | Step: {self._step_line}")

    def _highlight_active_cell(self) -> None:
        self.editor.tag_remove("cell_highlight", "1.0", tk.END)
        start_ln, end_ln = self._get_current_cell_range()
        if start_ln and end_ln and end_ln >= start_ln:
            self.editor.tag_add("cell_highlight", f"{start_ln}.0", f"{end_ln}.end+1c")
        self.editor.tag_raise("sel")

    def _on_cursor_moved(self, _event=None) -> None:
        cursor_line = self._get_cursor_line()
        if self._step_file != self.current_path:
            self._step_file = self.current_path
            self._step_line = cursor_line
        self._update_cursor_status()
        self._highlight_active_cell()

    def _active_venv_root(self) -> Path | None:
        parent = self.selected_python.parent
        if parent.name in {"bin", "Scripts"}:
            candidate = parent.parent
            if (candidate / "pyvenv.cfg").is_file() or (candidate / "conda-meta").is_dir():
                return candidate
        return None

    def _update_env_label(self) -> None:
        venv_root = self._active_venv_root()
        if venv_root:
            outside = bool(self.repo_root and not venv_root.is_relative_to(self.repo_root))
            tag = f"external venv: {venv_root.name}" if outside else f"venv ({venv_root.name})"
        else:
            tag = "system/PyLaghu python"
        self.env_label.config(text=f"Interpreter [{tag}]: {self.selected_python}")

    def _set_selected_python(self, python_exe: Path, persist: bool = True) -> None:
        self.selected_python = python_exe.resolve()
        self._update_env_label()
        self._stop_session()
        if persist and self.repo_root:
            save_venv_for_repo(self.repo_root, self.selected_python)

    def detect_repo_venv(self, prefer_saved: bool = False) -> None:
        if not self.repo_root:
            self._set_selected_python(Path(sys.executable), persist=False)
            return

        if prefer_saved:
            saved_map = load_saved_venvs()
            saved_exe = saved_map.get(str(self.repo_root.resolve()))
            if saved_exe:
                candidate = Path(saved_exe)
                if candidate.is_file():
                    self._set_selected_python(candidate, persist=False)
                    return

        for name in CANDIDATE_VENV_NAMES:
            py_exe = venv_python_path(self.repo_root / name)
            if py_exe:
                self._set_selected_python(py_exe, persist=False)
                return

        self._set_selected_python(Path(sys.executable), persist=False)

    def choose_venv_folder_dialog(self) -> None:
        initial_dir = str(self.repo_root.parent) if self.repo_root else None
        selected_dir = filedialog.askdirectory(
            title="Select Virtual Environment Folder (inside or outside folder)",
            initialdir=initial_dir,
        )
        if not selected_dir:
            return

        venv_path = Path(selected_dir)
        py_exe = venv_python_path(venv_path)
        if not py_exe:
            messagebox.showwarning(
                "Python Not Found in Folder",
                f"Could not find a Python executable in:\n{venv_path}\n\n"
                "Expected Scripts/python.exe (Windows) or bin/python3 (macOS/Linux).\n"
                "Use 'Choose Python' to select the executable directly.",
            )
            return

        self._set_selected_python(py_exe, persist=True)

    def choose_python_dialog(self) -> None:
        initial_dir = str(self.repo_root.parent) if self.repo_root else None
        selected = filedialog.askopenfilename(
            title="Select Python Interpreter (venv or system)",
            initialdir=initial_dir,
            filetypes=[("Python executable", "python*;python*.exe"), ("All files", "*.*")],
        )
        if selected:
            self._set_selected_python(Path(selected), persist=True)

    def create_repo_venv(self) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return
        if self._creating_venv:
            return

        target_venv = self.repo_root / ".venv"
        if target_venv.exists():
            messagebox.showinfo("Already Exists", f"{target_venv} already exists. Detecting interpreter...")
            self.detect_repo_venv(prefer_saved=False)
            return

        self._creating_venv = True
        self.create_venv_btn.config(state=tk.DISABLED)
        self.write_output(f"Creating virtual environment at {target_venv}...\n")

        def worker() -> None:
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "venv", str(target_venv)],
                    cwd=str(self.repo_root),
                    capture_output=True,
                    text=True,
                )
            except OSError as exc:
                err = str(exc)
                self.root.after(0, lambda: self._finish_create_venv(False, err, target_venv))
                return

            detail = proc.stdout + (f"\n--- STDERR ---\n{proc.stderr}" if proc.stderr else "")
            self.root.after(0, lambda: self._finish_create_venv(proc.returncode == 0, detail, target_venv))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_create_venv(self, ok: bool, detail: str, target_venv: Path) -> None:
        self._creating_venv = False
        self.create_venv_btn.config(state=tk.NORMAL)
        if ok:
            if self.repo_root:
                self._refresh_repo_tree(force_snapshot=True)
            self.detect_repo_venv(prefer_saved=False)
            self.write_output(f"Virtual environment ready at {target_venv}\n{detail}".strip())
        else:
            self.write_output(f"Failed to create virtual environment:\n{detail}")

    def clear_output(self) -> None:
        self.output.config(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.config(state=tk.DISABLED)

    def write_output(self, text: str) -> None:
        self.output.config(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.insert(tk.END, text)
        self.output.config(state=tk.DISABLED)

    def append_output(self, text: str) -> None:
        self.output.config(state=tk.NORMAL)
        self.output.insert(tk.END, text + "\n")
        self.output.see(tk.END)
        self.output.config(state=tk.DISABLED)

    def _render_tabs(self) -> None:
        for child in self.tab_bar.winfo_children():
            child.destroy()

        for path, state in self.open_tabs.items():
            tab_frame = tk.Frame(self.tab_bar)
            tab_frame.pack(side=tk.LEFT, padx=2, pady=2)

            is_active = path == self.current_path
            star = " *" if state["dirty"] else ""
            btn = tk.Button(
                tab_frame,
                text=f"{path.name}{star}",
                relief=tk.SUNKEN if is_active else tk.RAISED,
                command=lambda p=path: self.switch_to_file(p),
            )
            btn.pack(side=tk.LEFT)

            close_btn = tk.Button(
                tab_frame,
                text="x",
                command=lambda p=path: self.close_tab(p),
            )
            close_btn.pack(side=tk.LEFT)

    def _sync_current_buffer(self) -> None:
        if self.current_path and self.current_path in self.open_tabs:
            self.open_tabs[self.current_path]["content"] = self.editor.get("1.0", "end-1c")

    def _on_editor_modified(self, _event=None) -> None:
        if self.editor.edit_modified():
            if self.current_path and self.current_path in self.open_tabs:
                if not self.open_tabs[self.current_path]["dirty"]:
                    self.open_tabs[self.current_path]["dirty"] = True
                    self._render_tabs()
            self._sync_line_numbers()
            self._schedule_syntax_highlighting(delay_ms=40)
            self.editor.edit_modified(False)

    def switch_to_file(self, path: Path) -> None:
        self._close_autocomplete()
        self._sync_current_buffer()
        self.current_path = path
        content = self.open_tabs[path]["content"]
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", content)
        self.editor.edit_modified(False)
        self._step_file = path
        self._step_line = 1
        self._highlight_step_line(None)
        self._highlight_active_cell()
        self._sync_line_numbers()
        self._apply_syntax_highlighting()
        self._render_tabs()

    def close_tab(self, path: Path) -> None:
        if path not in self.open_tabs:
            return
        self._close_autocomplete()
        if path == self.current_path:
            self._sync_current_buffer()

        if self.open_tabs[path]["dirty"]:
            choice = messagebox.askyesnocancel(
                "Unsaved Changes",
                f"Save changes to {path.name} before closing?",
            )
            if choice is None:
                return
            if choice:
                self._write_path(path, self.open_tabs[path]["content"])

        del self.open_tabs[path]
        if self.current_path == path:
            self.current_path = next(iter(self.open_tabs), None)
            self.editor.delete("1.0", tk.END)
            if self.current_path:
                self.editor.insert("1.0", self.open_tabs[self.current_path]["content"])
                self.editor.edit_modified(False)
                self._apply_syntax_highlighting()
            self._sync_line_numbers()

        self._render_tabs()

    def open_file_in_tab(self, path: Path) -> None:
        if path not in self.open_tabs:
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                messagebox.showwarning("Binary or Non-UTF-8 File", f"Cannot open {path.name} as UTF-8 text.")
                return
            except OSError as exc:
                messagebox.showerror("Read Error", f"Could not read {path.name}:\n{exc}")
                return
            self.open_tabs[path] = {"content": content, "dirty": False}
        self.switch_to_file(path)

    def _populate_tree(self, parent_id: str, folder: Path) -> None:
        self.tree.delete(*self.tree.get_children(parent_id))
        try:
            entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return

        for entry in entries:
            if entry.name in SKIP_DIRS:
                continue
            node_id = self.tree.insert(parent_id, "end", text=entry.name, values=[str(entry)])
            if entry.is_dir():
                self._populate_tree(node_id, entry)

    def load_repo(self, folder: Path) -> None:
        self._close_autocomplete()
        self._stop_session()
        self.stop_running_file()
        self.repo_root = folder.resolve()
        self.root.title(f"PyLaghu — {self.repo_root.name}")
        self.repo_label.config(text=f"Folder: {self.repo_root}")
        self.tree.delete(*self.tree.get_children())
        self.search_results.delete(0, tk.END)
        self._search_matches.clear()
        self.var_tree.delete(*self.var_tree.get_children())
        self.open_tabs.clear()
        self.current_path = None
        self._step_line = 1
        self._step_file = None
        self.editor.delete("1.0", tk.END)
        self._sync_line_numbers()
        self._render_tabs()
        self._refresh_repo_tree(force_snapshot=True)
        self.detect_repo_venv(prefer_saved=True)

    def open_repo_dialog(self) -> None:
        selected = filedialog.askdirectory(title="Select Project Folder")
        if selected:
            self.load_repo(Path(selected))
    
    def create_project_dialog(self) -> None:
        base_dir_str = filedialog.askdirectory(
            title="Select Parent Folder for New Project",
            initialdir=str(self.repo_root.parent) if self.repo_root else None,
        )
        if not base_dir_str:
            return

        project_name = simpledialog.askstring(
            "New Project",
            "Enter new project folder name:",
            initialvalue="my_project",
            parent=self.root,
        )
        if not project_name:
            return

        cleaned = project_name.strip().replace("\\", "/")
        if not cleaned or "/" in cleaned or cleaned in {".", ".."}:
            messagebox.showwarning("Invalid Project Name", "Enter a valid single folder name.")
            return

        project_dir = (Path(base_dir_str) / cleaned).resolve()
        if project_dir.exists():
            if not project_dir.is_dir():
                messagebox.showerror("Name Conflict", f"A file already exists at:\n{project_dir}")
                return
            open_existing = messagebox.askyesno(
                "Folder Already Exists",
                f"'{project_dir.name}' already exists. Open it as the project folder?",
            )
            if open_existing:
                self.load_repo(project_dir)
            return

        try:
            project_dir.mkdir(parents=True, exist_ok=False)
            starter_file = project_dir / "main.py"
            starter_file.write_text(
                '"""Starter script for PyLaghu project."""\n\n\ndef main() -> None:\n    print("Hello from PyLaghu!")\n\n\nif __name__ == "__main__":\n    main()\n',
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Create Project Error", f"Could not create project:\n{exc}")
            return

        self.load_repo(project_dir)
        self.open_file_in_tab(starter_file)
        self.editor.focus_set()

    def _on_tree_double_click(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        if values:
            target = Path(values[0])
            if target.is_file():
                self.open_file_in_tab(target)

    def _write_path(self, path: Path, content: str) -> bool:
        try:
            path.write_text(content, encoding="utf-8")
            self.open_tabs[path]["dirty"] = False
            self._repo_snapshot = self._build_repo_snapshot()
            return True
        except OSError as exc:
            messagebox.showerror("Save Error", f"Could not save {path.name}:\n{exc}")
            return False

    def save_current_file(self) -> None:
        if not self.current_path or self.current_path not in self.open_tabs:
            return
        self._sync_current_buffer()
        self._write_path(self.current_path, self.open_tabs[self.current_path]["content"])
        self._render_tabs()

    def save_all_dirty(self) -> None:
        self._sync_current_buffer()
        for path, state in list(self.open_tabs.items()):
            if state["dirty"]:
                self._write_path(path, state["content"])
        self._render_tabs()

    def search_in_repo(self) -> None:
        self.search_results.delete(0, tk.END)
        self._search_matches.clear()
        query = self.search_var.get().strip()
        if not self.repo_root or not query:
            return

        pattern = re.compile(re.escape(query), re.IGNORECASE)
        max_hits = 200

        for root_dir, dirs, files in os.walk(self.repo_root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in sorted(files):
                fpath = Path(root_dir) / fname
                if fpath.suffix.lower() in SKIP_EXTS:
                    continue
                try:
                    if fpath.stat().st_size > 1_000_000:
                        continue
                    lines = fpath.read_text(encoding="utf-8").splitlines()
                except (UnicodeDecodeError, OSError):
                    continue

                for idx, line in enumerate(lines, start=1):
                    if pattern.search(line):
                        rel = fpath.relative_to(self.repo_root)
                        snippet = line.strip()[:80]
                        self.search_results.insert(tk.END, f"{rel}:{idx}: {snippet}")
                        self._search_matches.append(fpath)
                        if len(self._search_matches) >= max_hits:
                            self.search_results.insert(tk.END, f"(Stopped at {max_hits} matches)")
                            return

        if not self._search_matches:
            self.search_results.insert(tk.END, f"No matches for '{query}'")

    def _on_search_result_double_click(self, _event=None) -> None:
        sel = self.search_results.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._search_matches):
            self.open_file_in_tab(self._search_matches[idx])

    # --- Variable Explorer & Table Viewer ---
    def _send_session_msg(self, payload: dict, timeout: float = 15.0) -> dict:
        proc = self._ensure_session()
        if not proc or not proc.stdin or not proc.stdout:
            return {"ok": False, "error": "Session process unavailable."}

        raw_payload = json.dumps(payload)
        result_box: dict = {"ok": False, "error": "Timed out."}
        done = threading.Event()

        def reader() -> None:
            try:
                proc.stdin.write(raw_payload + "\n")
                proc.stdin.flush()
                line = proc.stdout.readline()
                if line:
                    parsed = json.loads(line)
                    result_box.clear()
                    result_box.update(parsed)
                else:
                    err_out = proc.stderr.read() if proc.stderr else ""
                    result_box["error"] = f"Session exited unexpectedly.\n{err_out}".strip()
            except Exception as exc:
                result_box["error"] = f"Session communication error: {exc}"
            finally:
                done.set()

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        if not done.wait(timeout=timeout):
            self._stop_session()
            return {"ok": False, "error": f"Execution timed out after {timeout}s."}
        return result_box

    def refresh_session_vars(self) -> None:
        self.var_tree.delete(*self.var_tree.get_children())
        if not self.repo_root:
            return

        res = self._send_session_msg({"cmd": "vars"}, timeout=5.0)
        if not res.get("ok"):
            return

        for item in res.get("vars", []):
            self.var_tree.insert(
                "",
                "end",
                values=(
                    item.get("name", ""),
                    item.get("type", ""),
                    item.get("size", ""),
                    item.get("value", ""),
                ),
            )

    def inspect_explorer_expr(self, expr_override: str | None = None) -> None:
        expr = (expr_override if expr_override is not None else self.explorer_var.get()).strip()
        if not expr:
            return
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        res = self._send_session_msg({"cmd": "inspect", "expr": expr}, timeout=10.0)
        header = f"[Explorer: {expr}]"
        if res.get("error"):
            self.append_output(f"{header}\n--- ERROR ---\n{res['error'].rstrip()}")
        else:
            out = (res.get("output") or "").rstrip()
            self.append_output(f"{header}\n{out}" if out else header)

    def open_explorer_table_from_input(self) -> None:
        expr = self.explorer_var.get().strip()
        if expr:
            self.open_table_viewer(expr)

    def open_table_viewer(self, expr: str) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        res = self._send_session_msg({"cmd": "table", "expr": expr, "max_rows": 500}, timeout=10.0)
        if not res.get("ok") or not res.get("table"):
            err = res.get("error") or "Could not build table view."
            messagebox.showerror("Table Viewer Error", err)
            return

        table = res["table"]
        columns = table["columns"]
        rows = table["rows"]

        win = tk.Toplevel(self.root)
        win.title(f"{expr} — {table['title']}")
        win.geometry("880x500")

        top = tk.Frame(win)
        top.pack(fill=tk.X, padx=8, pady=6)
        tk.Label(top, text=f"Expression: {expr}   |   {table['title']} (showing up to 500 rows)", anchor="w").pack(
            side=tk.LEFT
        )
        tk.Button(top, text="Refresh", command=lambda: [win.destroy(), self.open_table_viewer(expr)]).pack(side=tk.RIGHT)

        container = tk.Frame(win)
        container.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        tv = ttk.Treeview(container, columns=columns, show="headings")
        for col in columns:
            tv.heading(col, text=col)
            tv.column(col, width=120, anchor="w")

        for r in rows:
            tv.insert("", "end", values=r)

        ysb = ttk.Scrollbar(container, orient="vertical", command=tv.yview)
        xsb = ttk.Scrollbar(container, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)

        tv.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

    def _on_var_tree_double_click(self, _event=None) -> None:
        sel = self.var_tree.selection()
        if not sel:
            return
        vals = self.var_tree.item(sel[0], "values")
        if vals:
            varname = str(vals[0])
            self.explorer_var.set(varname)
            self.open_table_viewer(varname)

    # --- Help / Object Inspector (Ctrl+I) ---
    def _symbol_at_cursor(self) -> str:
        line_no = self._get_cursor_line()
        col_no = int(self.editor.index(tk.INSERT).split(".")[1])
        line_text = self.editor.get(f"{line_no}.0", f"{line_no}.end")
        if not line_text:
            return ""
        left = col_no
        while left > 0 and (line_text[left - 1].isalnum() or line_text[left - 1] in {"_", "."}):
            left -= 1
        right = col_no
        while right < len(line_text) and (line_text[right].isalnum() or line_text[right] in {"_", "."}):
            right += 1
        return line_text[left:right].strip(".")

    def inspect_symbol_at_cursor(self) -> None:
        sym = self._symbol_at_cursor()
        if not sym:
            messagebox.showinfo("Object Inspector", "Place the cursor on a variable, function, or class name first.")
            return
        self.doc_symbol_var.set(sym)
        self.lookup_doc_symbol(sym)

    def lookup_doc_symbol(self, symbol: str) -> None:
        symbol = symbol.strip()
        if not symbol:
            return
        res = self._send_session_msg({"cmd": "doc", "symbol": symbol}, timeout=5.0)
        doc_text = res.get("doc", "No documentation returned.")
        self.help_text.config(state=tk.NORMAL)
        self.help_text.delete("1.0", tk.END)
        self.help_text.insert("1.0", doc_text)
        self.help_text.config(state=tk.DISABLED)
        self.right_notebook.select(self.help_tab)

    # --- Interactive Console (REPL) ---
    def _on_repl_history_up(self, _event=None) -> str:
        if not self._console_history:
            return "break"
        if self._console_history_idx == -1:
            self._console_history_idx = len(self._console_history) - 1
        elif self._console_history_idx > 0:
            self._console_history_idx -= 1
        self.repl_var.set(self._console_history[self._console_history_idx])
        self.repl_entry.icursor(tk.END)
        return "break"

    def _on_repl_history_down(self, _event=None) -> str:
        if not self._console_history or self._console_history_idx == -1:
            return "break"
        if self._console_history_idx < len(self._console_history) - 1:
            self._console_history_idx += 1
            self.repl_var.set(self._console_history[self._console_history_idx])
        else:
            self._console_history_idx = -1
            self.repl_var.set("")
        self.repl_entry.icursor(tk.END)
        return "break"

    def run_repl_command(self) -> None:
        raw = self.repl_var.get().strip()
        if not raw:
            return
        if not self._console_history or self._console_history[-1] != raw:
            self._console_history.append(raw)
        self._console_history_idx = -1
        self.repl_var.set("")

        mode = "exec"
        try:
            ast.parse(raw, mode="eval")
            mode = "eval"
        except SyntaxError:
            mode = "exec"

        res = self._eval_in_session(raw, mode=mode)
        self.append_output(self._format_session_result(f">>> {raw}", res))

    # --- Git Console ---
    def _parse_git_args(self, raw_cmd: str) -> list[str]:
        tokens = shlex.split(raw_cmd.strip(), posix=(os.name != "nt"))
        if tokens and tokens[0].lower() == "git":
            tokens = tokens[1:]
        return tokens

    def _on_git_cmd_history_up(self, _event=None) -> str:
        if not self._git_history:
            return "break"
        if self._git_history_idx == -1:
            self._git_history_idx = len(self._git_history) - 1
        elif self._git_history_idx > 0:
            self._git_history_idx -= 1
        self.git_cmd_var.set(self._git_history[self._git_history_idx])
        self.git_cmd_entry.icursor(tk.END)
        return "break"

    def _on_git_cmd_history_down(self, _event=None) -> str:
        if not self._git_history or self._git_history_idx == -1:
            return "break"
        if self._git_history_idx < len(self._git_history) - 1:
            self._git_history_idx += 1
            self.git_cmd_var.set(self._git_history[self._git_history_idx])
        else:
            self._git_history_idx = -1
            self.git_cmd_var.set("")
        self.git_cmd_entry.icursor(tk.END)
        return "break"

    def run_git_console_command(self) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return
        if self._git_busy:
            messagebox.showinfo("Git Busy", "Another Git command is already running.")
            return

        raw_cmd = self.git_cmd_var.get().strip()
        if not raw_cmd:
            return

        try:
            args = self._parse_git_args(raw_cmd)
        except ValueError as exc:
            self.write_output(f"Invalid Git command syntax:\n{exc}")
            return

        if not args:
            return

        if not self._git_history or self._git_history[-1] != raw_cmd:
            self._git_history.append(raw_cmd)
        self._git_history_idx = -1

        reload_on_ok = args[0] in {"pull", "checkout", "switch", "merge", "rebase", "stash", "reset", "cherry-pick"}
        repo_path = self.repo_root
        self._git_busy = True
        self.git_run_btn.config(state=tk.DISABLED)
        self.append_output(f"$ git {' '.join(args)} ...")

        def worker() -> None:
            try:
                proc = subprocess.run(
                    ["git", *args],
                    cwd=str(repo_path),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                parts = [f"$ git {' '.join(args)}"]
                if proc.stdout:
                    parts.append(proc.stdout.rstrip())
                if proc.stderr:
                    parts.append(f"--- STDERR ---\n{proc.stderr.rstrip()}")
                parts.append(f"[Exit code: {proc.returncode}]")
                output_text = "\n".join(parts)
                ok = proc.returncode == 0
            except FileNotFoundError:
                output_text = "Git executable was not found on PATH."
                ok = False
            except subprocess.TimeoutExpired:
                output_text = "Git command timed out after 60 seconds."
                ok = False
            except OSError as exc:
                output_text = f"Failed to run git command:\n{exc}"
                ok = False

            self.root.after(0, lambda: self._finish_git_console(output_text, ok, reload_on_ok))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_git_console(self, output_text: str, ok: bool, reload_tabs_on_success: bool) -> None:
        self._git_busy = False
        self.git_run_btn.config(state=tk.NORMAL)
        self.append_output(output_text)
        if self.repo_root:
            self._refresh_repo_tree(force_snapshot=True)
        if ok and reload_tabs_on_success:
            self._reload_clean_open_tabs()

    def _reload_clean_open_tabs(self) -> None:
        self._sync_current_buffer()
        for path, state in list(self.open_tabs.items()):
            if not state["dirty"] and path.is_file():
                try:
                    fresh = path.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                state["content"] = fresh
                if path == self.current_path:
                    self.editor.delete("1.0", tk.END)
                    self.editor.insert("1.0", fresh)
                    self.editor.edit_modified(False)
                    self._sync_line_numbers()
                    self._apply_syntax_highlighting()

    # --- Execution Engine (Cells, Step Line, Selection, Function, Full File) ---
    def _build_run_env(self) -> dict[str, str]:
        env = os.environ.copy()
        if self.repo_root:
            existing_pythonpath = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{self.repo_root}{os.pathsep}{existing_pythonpath}"
                if existing_pythonpath
                else str(self.repo_root)
            )

        venv_root = self._active_venv_root()
        if venv_root:
            env["VIRTUAL_ENV"] = str(venv_root)
            scripts_dir = str(self.selected_python.parent)
            env["PATH"] = f"{scripts_dir}{os.pathsep}{env.get('PATH', '')}"
            env.pop("PYTHONHOME", None)

        return env

    def _stop_session(self) -> None:
        if self._session_proc and self._session_proc.poll() is None:
            try:
                self._session_proc.terminate()
                self._session_proc.wait(timeout=2)
            except Exception:
                try:
                    self._session_proc.kill()
                except Exception:
                    pass
        self._session_proc = None
        self._session_python = None
        self._session_repo = None

    def _ensure_session(self) -> subprocess.Popen[str] | None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return None
        if not self.selected_python.is_file():
            messagebox.showerror("Missing Interpreter", f"Interpreter not found:\n{self.selected_python}")
            return None

        if (
            self._session_proc is None
            or self._session_proc.poll() is not None
            or self._session_python != self.selected_python
            or self._session_repo != self.repo_root
        ):
            self._stop_session()
            creationflags = (
                subprocess.CREATE_NO_WINDOW
                if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW")
                else 0
            )
            self._session_proc = subprocess.Popen(
                [str(self.selected_python), "-u", "-c", SESSION_RUNNER_CODE],
                cwd=str(self.repo_root),
                env=self._build_run_env(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                creationflags=creationflags,
            )
            self._session_python = self.selected_python
            self._session_repo = self.repo_root

        return self._session_proc

    def _eval_in_session(self, code: str, mode: str = "exec", timeout: float = 20.0) -> dict:
        res = self._send_session_msg({"cmd": "exec", "code": code, "mode": mode}, timeout=timeout)
        self.refresh_session_vars()
        return res

    def reset_session(self) -> None:
        self._stop_session()
        self._step_line = self._get_cursor_line()
        self._highlight_step_line(None)
        self.var_tree.delete(*self.var_tree.get_children())
        self.append_output("[Kernel reset — namespace & variables cleared]")

    def _format_session_result(self, header: str, res: dict) -> str:
        parts = [header]
        if res.get("stdout"):
            parts.append(res["stdout"].rstrip())
        if res.get("stderr"):
            parts.append(f"--- STDERR ---\n{res['stderr'].rstrip()}")
        if res.get("error"):
            parts.append(f"--- ERROR ---\n{res['error'].rstrip()}")
        return "\n".join(parts)

    def _get_current_cell_range(self) -> tuple[int, int]:
        lines = self.editor.get("1.0", "end-1c").splitlines()
        total = len(lines)
        if total == 0:
            return (0, 0)
        cur = min(max(self._get_cursor_line(), 1), total)

        start = 1
        for i in range(cur, 0, -1):
            if CELL_MARKER_RE.match(lines[i - 1]):
                start = i
                break

        end = total
        for i in range(cur + 1, total + 1):
            if CELL_MARKER_RE.match(lines[i - 1]):
                end = i - 1
                break

        return (start, end)

    def run_current_cell(self, advance: bool = False) -> None:
        if not self.repo_root or not self.current_path:
            messagebox.showwarning("No File Open", "Open a project folder and select a file first.")
            return

        self._sync_current_buffer()
        lines = self.editor.get("1.0", "end-1c").splitlines()
        total = len(lines)
        if total == 0:
            return

        start_ln, end_ln = self._get_current_cell_range()
        cell_lines = lines[start_ln - 1 : end_ln]
        code = textwrap.dedent("\n".join(cell_lines))
        header = f"[Cell lines {start_ln}-{end_ln}]"
        res = self._eval_in_session(code, mode="exec")
        self.append_output(self._format_session_result(header, res))

        if advance and end_ln < total:
            next_ln = end_ln + 1
            self.editor.mark_set(tk.INSERT, f"{next_ln}.0")
            self.editor.see(f"{next_ln}.0")
            self._highlight_active_cell()
            self._update_cursor_status()

    def step_next_line(self) -> None:
        if not self.repo_root or not self.current_path:
            messagebox.showwarning("No File Open", "Open a project folder and select a file first.")
            return

        self._sync_current_buffer()
        lines = self.editor.get("1.0", "end-1c").splitlines()
        total_lines = len(lines)
        if total_lines == 0:
            return

        if self._step_file != self.current_path:
            self._step_file = self.current_path
            self._step_line = self._get_cursor_line()

        while self._step_line <= total_lines:
            line_text = lines[self._step_line - 1]
            stripped = line_text.strip()
            if not stripped or stripped.startswith("#"):
                self._step_line += 1
                continue

            current_lineno = self._step_line
            self._highlight_step_line(current_lineno)

            res = self._eval_in_session(line_text, mode="exec")
            if not res.get("ok") and not res.get("stdout") and stripped:
                try:
                    ast.parse(stripped, mode="eval")
                    eval_res = self._eval_in_session(stripped, mode="eval")
                    if eval_res.get("ok"):
                        res = eval_res
                except SyntaxError:
                    pass

            formatted = self._format_session_result(f"[Step line {current_lineno}] {stripped}", res)
            self.append_output(formatted)

            self._step_line += 1
            if self._step_line <= total_lines:
                self._highlight_step_line(self._step_line)
            return

        self._highlight_step_line(None)
        self.append_output("[Reached end of file]")

    def run_selected_lines(self) -> None:
        if not self.repo_root or not self.current_path:
            messagebox.showwarning("No File Open", "Open a project folder and select a file first.")
            return

        self._sync_current_buffer()
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            start_line = int(str(sel_ranges[0]).split(".")[0])
            end_line = int(str(sel_ranges[1]).split(".")[0])
            snippet = self.editor.get(f"{start_line}.0", f"{end_line}.end")
            header = f"[Selection lines {start_line}-{end_line}]"
        else:
            line_no = self._get_cursor_line()
            snippet = self.editor.get(f"{line_no}.0", f"{line_no}.end")
            header = f"[Current line {line_no}]"

        if not snippet.strip():
            return

        dedented = textwrap.dedent(snippet)
        res = self._eval_in_session(dedented, mode="exec")
        self.append_output(self._format_session_result(header, res))

    def run_current_function(self) -> None:
        if not self.repo_root or not self.current_path:
            messagebox.showwarning("No File Open", "Open a project folder and select a file first.")
            return

        self._sync_current_buffer()
        source = self.editor.get("1.0", "end-1c")
        cursor_line = self._get_cursor_line()

        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            self.append_output(f"[Function error] SyntaxError in file: {exc}")
            return

        target_fn: ast.FunctionDef | ast.AsyncFunctionDef | None = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                end_lineno = getattr(node, "end_lineno", node.lineno)
                if node.lineno <= cursor_line <= end_lineno:
                    if target_fn is None or node.lineno >= target_fn.lineno:
                        target_fn = node

        if target_fn is None:
            messagebox.showinfo("No Function Found", f"No function definition found at line {cursor_line}.")
            return

        lines = source.splitlines()
        end_lineno = getattr(target_fn, "end_lineno", target_fn.lineno)
        fn_block = "\n".join(lines[target_fn.lineno - 1 : end_lineno])
        fn_code = textwrap.dedent(fn_block)

        def_res = self._eval_in_session(fn_code, mode="exec")
        header = f"[Function {target_fn.name} (lines {target_fn.lineno}-{end_lineno})]"
        if not def_res.get("ok"):
            self.append_output(self._format_session_result(header, def_res))
            return

        args = target_fn.args
        has_required_positional = len(args.posonlyargs) + len(args.args) - len(args.defaults) > 0
        has_required_kwonly = any(d is None for d in args.kw_defaults)

        if not has_required_positional and not has_required_kwonly:
            call_expr = (
                f"await {target_fn.name}()"
                if isinstance(target_fn, ast.AsyncFunctionDef)
                else f"{target_fn.name}()"
            )
            if isinstance(target_fn, ast.AsyncFunctionDef):
                call_code = (
                    f"import asyncio\n_val = asyncio.run({call_expr})\nif _val is not None:\n    print(repr(_val))"
                )
            else:
                call_code = f"_val = {call_expr}\nif _val is not None:\n    print(repr(_val))"
            call_res = self._eval_in_session(call_code, mode="exec")
            combined = {
                "stdout": (def_res.get("stdout", "") + call_res.get("stdout", "")),
                "stderr": (def_res.get("stderr", "") + call_res.get("stderr", "")),
                "error": call_res.get("error"),
            }
            self.append_output(self._format_session_result(f"{header} -> called {target_fn.name}()", combined))
        else:
            self.append_output(
                f"{header} -> defined in session (has parameters; call `{target_fn.name}(...)` in Console)"
            )

    def stop_running_file(self) -> None:
        proc = self._run_file_proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self._run_file_proc = None
        self._run_file_busy = False
        self.run_file_btn.config(state=tk.NORMAL)
        self.stop_run_btn.config(state=tk.DISABLED)

    def run_active_file(self) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return
        if not self.current_path or self.current_path.suffix != ".py":
            messagebox.showwarning("Select a Python Script", "Open a .py file to run.")
            return
        if not self.selected_python.is_file():
            messagebox.showerror("Missing Interpreter", f"Interpreter not found:\n{self.selected_python}")
            return
        if self._run_file_busy:
            messagebox.showinfo("Process Running", "A script is already running. Click Stop first.")
            return

        self.save_all_dirty()
        script_path = self.current_path
        repo_dir = self.repo_root
        env = self._build_run_env()
        source_text = self.editor.get("1.0", "end-1c")

        # If script invokes streamlit, run via `streamlit run` so Streamlit server starts cleanly
        uses_streamlit = bool(re.search(r"\bimport\s+streamlit\b|\bfrom\s+streamlit\b", source_text))
        cmd = (
            [str(self.selected_python), "-m", "streamlit", "run", str(script_path)]
            if uses_streamlit
            else [str(self.selected_python), "-u", str(script_path)]
        )

        self._run_file_busy = True
        self.run_file_btn.config(state=tk.DISABLED)
        self.stop_run_btn.config(state=tk.NORMAL)
        self.append_output(f"[Run File: {script_path.name}] (running in background — UI stays responsive)")

        def worker() -> None:
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(repo_dir),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                self._run_file_proc = proc

                def stream_pipe(pipe, prefix: str) -> None:
                    if not pipe:
                        return
                    for line in iter(pipe.readline, ""):
                        txt = line.rstrip("\r\n")
                        if txt:
                            self.root.after(0, lambda m=f"{prefix}{txt}": self.append_output(m))
                    pipe.close()

                t_out = threading.Thread(target=stream_pipe, args=(proc.stdout, ""), daemon=True)
                t_err = threading.Thread(target=stream_pipe, args=(proc.stderr, "[STDERR] "), daemon=True)
                t_out.start()
                t_err.start()

                rc = proc.wait()
                t_out.join(timeout=2)
                t_err.join(timeout=2)
                msg = f"[Exit code: {rc} — {script_path.name}]"
            except OSError as exc:
                msg = f"Failed to start Python process:\n{exc}"

            self.root.after(0, lambda m=msg: self._finish_run_file(m))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_run_file(self, status_msg: str) -> None:
        self._run_file_proc = None
        self._run_file_busy = False
        self.run_file_btn.config(state=tk.NORMAL)
        self.stop_run_btn.config(state=tk.DISABLED)
        self.append_output(status_msg)

    def _on_close(self) -> None:
        if self._auto_refresh_after_id is not None:
            try:
                self.root.after_cancel(self._auto_refresh_after_id)
            except Exception:
                pass
        self._close_autocomplete()
        self._sync_current_buffer()
        dirty_files = [p for p, s in self.open_tabs.items() if s["dirty"]]
        if dirty_files:
            choice = messagebox.askyesnocancel(
                "Unsaved Changes",
                f"You have {len(dirty_files)} unsaved file(s). Save all before exiting?",
            )
            if choice is None:
                return
            if choice:
                self.save_all_dirty()
        self.stop_running_file()
        self._stop_session()
        self.root.destroy()


def main() -> None:
    sys.excepthook = log_exception
    initial_repo: Path | None = None
    if len(sys.argv) > 1:
        candidate = Path(sys.argv[1])
        if candidate.is_dir():
            initial_repo = candidate

    root = tk.Tk()
    ide = PyLaghuIDE(root, initial_repo=initial_repo)

    def on_tk_error(exc: type[BaseException], val: BaseException, tb: object) -> None:
        log_exception(exc, val, tb)
        messagebox.showerror("Unexpected Error", f"An error occurred. Details were written to:\n{LOG_FILE}")

    root.report_callback_exception = on_tk_error
    ide.root.mainloop()


if __name__ == "__main__":
    main()