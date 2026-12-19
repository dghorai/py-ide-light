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
THEME_CONFIG_FILE = APP_DIR / "pylaghu_theme.json"

# Theme palettes for eye comfort (light & dark)
THEMES: dict[str, dict] = {
    "Light Slate": {
        "surface_bg": "#f8fafc",
        "panel_bg": "#ffffff",
        "subtle_bg": "#f1f5f9",
        "accent_bg": "#e2e8f0",
        "accent_active": "#dbeafe",
        "border_hairline": "#cbd5e1",
        "text_primary": "#0f172a",
        "text_muted": "#475569",
        "exec_bg": "#eef2f6",
        "exec_btn_bg": "#e2e8f0",
        "exec_btn_active_bg": "#cbd5e1",
        "primary_btn_bg": "#2563eb",
        "primary_btn_fg": "#ffffff",
        "primary_btn_active_bg": "#1d4ed8",
        "stop_btn_bg": "#fee2e2",
        "stop_btn_fg": "#991b1b",
        "stop_btn_active_bg": "#fecaca",
        "step_highlight_bg": "#93c5fd",
        "step_highlight_fg": "#0f172a",
        "cell_highlight_bg": "#dbeafe",
        "selection_bg": "#2563eb",
        "selection_fg": "#ffffff",
        "find_match_bg": "#fde047",
        "find_match_fg": "#0f172a",
        "current_find_bg": "#f97316",
        "current_find_fg": "#ffffff",
        "syntax": {
            "keyword": "#7e22ce",
            "class_name": "#0e7490",
            "func_name": "#4338ca",
            "imported_lib": "#1d4ed8",
            "string": "#047857",
            "comment": "#64748b",
            "variable": "#1e293b",
            "error": "#dc2626",
        },
    },
    "Warm Paper": {
        "surface_bg": "#f6f1e7",
        "panel_bg": "#fcfaf5",
        "subtle_bg": "#ede5d5",
        "accent_bg": "#dfd3be",
        "accent_active": "#d4e2d4",
        "border_hairline": "#cbbba0",
        "text_primary": "#2b241b",
        "text_muted": "#6b5e4c",
        "exec_bg": "#e9e2d4",
        "exec_btn_bg": "#ddd3c0",
        "exec_btn_active_bg": "#cfc2aa",
        "primary_btn_bg": "#2f6f4e",
        "primary_btn_fg": "#ffffff",
        "primary_btn_active_bg": "#24583d",
        "stop_btn_bg": "#f6d6d6",
        "stop_btn_fg": "#8a2323",
        "stop_btn_active_bg": "#ebbaba",
        "step_highlight_bg": "#a7d3bc",
        "step_highlight_fg": "#1b2a20",
        "cell_highlight_bg": "#e4ede6",
        "selection_bg": "#2f6f4e",
        "selection_fg": "#ffffff",
        "find_match_bg": "#f5d77f",
        "find_match_fg": "#2b241b",
        "current_find_bg": "#d97706",
        "current_find_fg": "#ffffff",
        "syntax": {
            "keyword": "#8b2f7a",
            "class_name": "#1b6b7a",
            "func_name": "#3b4fa3",
            "imported_lib": "#24588a",
            "string": "#246b45",
            "comment": "#7a6d5d",
            "variable": "#2b241b",
            "error": "#b91c1c",
        },
    },
    "Nord Frost": {
        "surface_bg": "#e5e9f0",
        "panel_bg": "#eceff4",
        "subtle_bg": "#d8dee9",
        "accent_bg": "#c8d0de",
        "accent_active": "#bfcde0",
        "border_hairline": "#b4bfd0",
        "text_primary": "#2e3440",
        "text_muted": "#4c566a",
        "exec_bg": "#dfe5ee",
        "exec_btn_bg": "#cfd8e6",
        "exec_btn_active_bg": "#becad9",
        "primary_btn_bg": "#5e81ac",
        "primary_btn_fg": "#ffffff",
        "primary_btn_active_bg": "#4c6b92",
        "stop_btn_bg": "#f3d5da",
        "stop_btn_fg": "#9b2c3b",
        "stop_btn_active_bg": "#e8bcc4",
        "step_highlight_bg": "#88c0d0",
        "step_highlight_fg": "#2e3440",
        "cell_highlight_bg": "#d8e3ee",
        "selection_bg": "#5e81ac",
        "selection_fg": "#ffffff",
        "find_match_bg": "#ebcb8b",
        "find_match_fg": "#2e3440",
        "current_find_bg": "#d08770",
        "current_find_fg": "#ffffff",
        "syntax": {
            "keyword": "#81a1c1",
            "class_name": "#8fbcbb",
            "func_name": "#5e81ac",
            "imported_lib": "#4c566a",
            "string": "#5e8c6a",
            "comment": "#616e88",
            "variable": "#2e3440",
            "error": "#bf616a",
        },
    },
    "Midnight Dark": {
        "surface_bg": "#0f172a",
        "panel_bg": "#111827",
        "subtle_bg": "#1e293b",
        "accent_bg": "#334155",
        "accent_active": "#1d4ed8",
        "border_hairline": "#334155",
        "text_primary": "#e2e8f0",
        "text_muted": "#94a3b8",
        "exec_bg": "#162033",
        "exec_btn_bg": "#22304a",
        "exec_btn_active_bg": "#2d4061",
        "primary_btn_bg": "#3b82f6",
        "primary_btn_fg": "#ffffff",
        "primary_btn_active_bg": "#2563eb",
        "stop_btn_bg": "#450a0a",
        "stop_btn_fg": "#fca5a5",
        "stop_btn_active_bg": "#7f1d1d",
        "step_highlight_bg": "#1d4ed8",
        "step_highlight_fg": "#f8fafc",
        "cell_highlight_bg": "#172036",
        "selection_bg": "#2563eb",
        "selection_fg": "#ffffff",
        "find_match_bg": "#854d0e",
        "find_match_fg": "#fef08a",
        "current_find_bg": "#ea580c",
        "current_find_fg": "#ffffff",
        "syntax": {
            "keyword": "#c084fc",
            "class_name": "#22d3ee",
            "func_name": "#818cf8",
            "imported_lib": "#60a5fa",
            "string": "#34d399",
            "comment": "#94a3b8",
            "variable": "#e2e8f0",
            "error": "#f87171",
        },
    },
    "Catppuccin Mocha": {
        "surface_bg": "#181825",
        "panel_bg": "#1e1e2e",
        "subtle_bg": "#313244",
        "accent_bg": "#45475a",
        "accent_active": "#585b70",
        "border_hairline": "#45475a",
        "text_primary": "#cdd6f4",
        "text_muted": "#a6adc8",
        "exec_bg": "#242436",
        "exec_btn_bg": "#36364d",
        "exec_btn_active_bg": "#474763",
        "primary_btn_bg": "#89b4fa",
        "primary_btn_fg": "#11111b",
        "primary_btn_active_bg": "#74c7ec",
        "stop_btn_bg": "#4c2432",
        "stop_btn_fg": "#f38ba8",
        "stop_btn_active_bg": "#6e3246",
        "step_highlight_bg": "#45475a",
        "step_highlight_fg": "#f5e0dc",
        "cell_highlight_bg": "#252638",
        "selection_bg": "#89b4fa",
        "selection_fg": "#11111b",
        "find_match_bg": "#5c4b1e",
        "find_match_fg": "#f9e2af",
        "current_find_bg": "#fab387",
        "current_find_fg": "#11111b",
        "syntax": {
            "keyword": "#cba6f7",
            "class_name": "#89dceb",
            "func_name": "#89b4fa",
            "imported_lib": "#74c7ec",
            "string": "#a6e3a1",
            "comment": "#7f849c",
            "variable": "#cdd6f4",
            "error": "#f38ba8",
        },
    },
}

DEFAULT_THEME_NAME = "Light Slate"

AUTO_CLOSE_PAIRS: dict[str, str] = {
    "(": ")",
    "[": "]",
    "{": "}",
    '"': '"',
    "'": "'",
}
AUTO_CLOSE_CLOSERS = set(AUTO_CLOSE_PAIRS.values())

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


def load_saved_theme() -> str:
    if not THEME_CONFIG_FILE.is_file():
        return DEFAULT_THEME_NAME
    try:
        data = json.loads(THEME_CONFIG_FILE.read_text(encoding="utf-8"))
        name = data.get("theme") if isinstance(data, dict) else None
        return name if name in THEMES else DEFAULT_THEME_NAME
    except (OSError, json.JSONDecodeError):
        return DEFAULT_THEME_NAME


def save_theme_choice(theme_name: str) -> None:
    try:
        THEME_CONFIG_FILE.write_text(json.dumps({"theme": theme_name}, indent=2), encoding="utf-8")
    except OSError:
        pass


def _hidden_subprocess_kwargs() -> dict:
    if os.name != "nt":
        return {}
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {"creationflags": creationflags, "startupinfo": startupinfo}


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
        self.current_theme_name = load_saved_theme()
        self.theme = THEMES[self.current_theme_name]
        self.root.title(f"PyLaghu v{__version__} — Lightweight Python IDE")
        self.root.geometry("1380x840")
        self.root.configure(bg=self.theme["surface_bg"])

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

        # Track themed widgets
        self._surface_labels: list[tk.Label] = []
        self._surface_frames: list[tk.Frame] = []
        self._panel_labels: list[tk.Label] = []
        self._panel_frames: list[tk.Frame] = []
        self._muted_labels: list[tk.Label] = []
        self._flat_buttons: list[tuple[tk.Button, str, str, str]] = []
        self._flat_entries: list[tk.Entry] = []
        self._listboxes: list[tk.Listbox] = []
        self._scrolled_texts: list[scrolledtext.ScrolledText] = []
        self._menus: list[tk.Menu] = []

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

        # In-editor Find & Replace bar state (no keyboard 'f'/'F' interception)
        self._find_bar: tk.Frame | None = None
        self._find_var = tk.StringVar()
        self._replace_var = tk.StringVar()
        self._find_matches: list[tuple[str, str]] = []
        self._find_idx: int = -1

        self._configure_flat_theme()
        self._build_ui()
        self.apply_theme(self.current_theme_name, persist=False)
        self._update_env_label()
        self._bind_shortcuts()
        self._schedule_auto_refresh()

        if initial_repo and initial_repo.is_dir():
            self.load_repo(initial_repo)

    def _configure_flat_theme(self) -> None:
        t = self.theme
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure(".", background=t["surface_bg"], foreground=t["text_primary"], borderwidth=0, relief="flat")
        style.configure("TFrame", background=t["surface_bg"], relief="flat")
        style.configure("TPanedwindow", background=t["border_hairline"], sashwidth=2, relief="flat")
        style.configure("TNotebook", background=t["surface_bg"], tabmargins=[0, 0, 0, 0], borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=t["subtle_bg"],
            foreground=t["text_muted"],
            padding=[10, 6],
            borderwidth=0,
            focuscolor="",
            font=("Segoe UI", 9),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", t["panel_bg"]), ("active", t["subtle_bg"])],
            foreground=[("selected", t["text_primary"]), ("active", t["text_primary"])],
            font=[("selected", ("Segoe UI", 9)), ("active", ("Segoe UI", 9))],
            padding=[("selected", [10, 6]), ("active", [10, 6])],
        )
        style.configure(
            "Treeview",
            background=t["panel_bg"],
            fieldbackground=t["panel_bg"],
            foreground=t["text_primary"],
            borderwidth=0,
            relief="flat",
            rowheight=24,
        )
        style.configure(
            "Treeview.Heading",
            background=t["subtle_bg"],
            foreground=t["text_primary"],
            borderwidth=0,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Treeview", background=[("selected", t["selection_bg"])], foreground=[("selected", t["selection_fg"])])
        style.configure("Vertical.TScrollbar", background=t["subtle_bg"], troughcolor=t["surface_bg"], borderwidth=0, relief="flat")
        style.configure("Horizontal.TScrollbar", background=t["subtle_bg"], troughcolor=t["surface_bg"], borderwidth=0, relief="flat")
        style.configure(
            "TCombobox",
            fieldbackground=t["panel_bg"],
            background=t["accent_bg"],
            foreground=t["text_primary"],
            arrowcolor=t["text_primary"],
            borderwidth=0,
        )

    def apply_theme(self, theme_name: str, persist: bool = True) -> None:
        if theme_name not in THEMES:
            return
        self.current_theme_name = theme_name
        self.theme = THEMES[theme_name]
        t = self.theme

        self.root.configure(bg=t["surface_bg"])
        self._configure_flat_theme()

        for fr in self._surface_frames:
            if fr.winfo_exists():
                fr.configure(bg=t["surface_bg"])
        for lbl in self._surface_labels:
            if lbl.winfo_exists():
                lbl.configure(bg=t["surface_bg"], fg=t["text_primary"])
        for fr in self._panel_frames:
            if fr.winfo_exists():
                fr.configure(bg=t["panel_bg"])
        for lbl in self._panel_labels:
            if lbl.winfo_exists():
                lbl.configure(bg=t["panel_bg"], fg=t["text_primary"])
        for lbl in self._muted_labels:
            if lbl.winfo_exists():
                lbl.configure(bg=lbl.master.cget("bg"), fg=t["text_muted"])

        if hasattr(self, "exec_bar") and self.exec_bar.winfo_exists():
            self.exec_bar.configure(bg=t["exec_bg"])
            self.step_status_label.configure(bg=t["exec_bg"], fg=t["text_primary"])

        for btn, role, custom_bg, custom_fg in self._flat_buttons:
            if not btn.winfo_exists():
                continue
            if role == "primary":
                btn.configure(bg=t["primary_btn_bg"], fg=t["primary_btn_fg"], activebackground=t["primary_btn_active_bg"], activeforeground=t["primary_btn_fg"])
            elif role == "stop":
                btn.configure(bg=t["stop_btn_bg"], fg=t["stop_btn_fg"], activebackground=t["stop_btn_active_bg"], activeforeground=t["stop_btn_fg"])
            elif role == "exec":
                btn.configure(bg=t["exec_btn_bg"], fg=t["text_primary"], activebackground=t["exec_btn_active_bg"], activeforeground=t["text_primary"])
            elif role == "custom" and custom_bg and custom_fg:
                btn.configure(bg=custom_bg, fg=custom_fg, activebackground=t["accent_active"], activeforeground=custom_fg)
            else:
                btn.configure(bg=t["accent_bg"], fg=t["text_primary"], activebackground=t["accent_active"], activeforeground=t["text_primary"])

        for ent in self._flat_entries:
            if ent.winfo_exists():
                ent.configure(
                    bg=t["panel_bg"],
                    fg=t["text_primary"],
                    insertbackground=t["text_primary"],
                    highlightbackground=t["border_hairline"],
                    highlightcolor=t["selection_bg"],
                )

        for lb in self._listboxes:
            if lb.winfo_exists():
                lb.configure(
                    bg=t["panel_bg"],
                    fg=t["text_primary"],
                    highlightbackground=t["border_hairline"],
                    selectbackground=t["selection_bg"],
                    selectforeground=t["selection_fg"],
                )

        for st in self._scrolled_texts:
            if st.winfo_exists():
                st.configure(
                    bg=t["panel_bg"],
                    fg=t["text_primary"],
                    highlightbackground=t["border_hairline"],
                )

        for menu in self._menus:
            if menu.winfo_exists():
                menu.configure(bg=t["panel_bg"], fg=t["text_primary"])

        if hasattr(self, "tab_bar") and self.tab_bar.winfo_exists():
            self.tab_bar.configure(bg=t["subtle_bg"])
            self._render_tabs()

        if self._find_bar is not None and self._find_bar.winfo_exists():
            self._find_bar.configure(bg=t["subtle_bg"])
            for row in self._find_bar.winfo_children():
                if isinstance(row, tk.Frame):
                    row.configure(bg=t["subtle_bg"])
                    for child in row.winfo_children():
                        if isinstance(child, tk.Label):
                            is_muted = child is getattr(self, "_find_count_label", None)
                            child.configure(bg=t["subtle_bg"], fg=t["text_muted"] if is_muted else t["text_primary"])
                elif isinstance(row, tk.Label):
                    is_muted = row is getattr(self, "_find_count_label", None)
                    row.configure(bg=t["subtle_bg"], fg=t["text_muted"] if is_muted else t["text_primary"])

        if hasattr(self, "line_numbers") and self.line_numbers.winfo_exists():
            self.line_numbers.configure(bg=t["subtle_bg"], fg=t["text_muted"])

        if hasattr(self, "editor") and self.editor.winfo_exists():
            self.editor.configure(bg=t["panel_bg"], fg=t["text_primary"], insertbackground=t["text_primary"])
            self.editor.tag_configure("sel", background=t["selection_bg"], foreground=t["selection_fg"])
            self.editor.tag_configure("step_highlight", background=t["step_highlight_bg"], foreground=t["step_highlight_fg"])
            self.editor.tag_configure("cell_highlight", background=t["cell_highlight_bg"])
            self.editor.tag_configure("find_match", background=t["find_match_bg"], foreground=t["find_match_fg"])
            self.editor.tag_configure("current_find_match", background=t["current_find_bg"], foreground=t["current_find_fg"])
            self._configure_syntax_tags()
            self._apply_syntax_highlighting()

        if self._ac_listbox is not None and self._ac_listbox.winfo_exists():
            self._ac_listbox.configure(
                bg=t["panel_bg"],
                fg=t["text_primary"],
                highlightbackground=t["border_hairline"],
                selectbackground=t["selection_bg"],
                selectforeground=t["selection_fg"],
            )

        if persist:
            save_theme_choice(theme_name)

    def _make_flat_button(
        self,
        parent: tk.Widget,
        text: str,
        command,
        role: str = "default",
        bg: str | None = None,
        fg: str | None = None,
        active_bg: str | None = None,
        padx: int = 10,
        pady: int = 4,
        state: str = tk.NORMAL,
    ) -> tk.Button:
        t = self.theme
        if role == "primary":
            resolved_bg = t["primary_btn_bg"]
            resolved_fg = t["primary_btn_fg"]
            resolved_active = t["primary_btn_active_bg"]
        elif role == "stop":
            resolved_bg = t["stop_btn_bg"]
            resolved_fg = t["stop_btn_fg"]
            resolved_active = t["stop_btn_active_bg"]
        elif role == "exec":
            resolved_bg = t["exec_btn_bg"]
            resolved_fg = t["text_primary"]
            resolved_active = t["exec_btn_active_bg"]
        elif role == "custom" and bg and fg:
            resolved_bg = bg
            resolved_fg = fg
            resolved_active = active_bg or t["accent_active"]
        else:
            resolved_bg = bg or t["accent_bg"]
            resolved_fg = fg or t["text_primary"]
            resolved_active = active_bg or t["accent_active"]

        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=resolved_bg,
            fg=resolved_fg,
            activebackground=resolved_active,
            activeforeground=resolved_fg,
            disabledforeground="#94a3b8",
            relief=tk.FLAT,
            overrelief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=padx,
            pady=pady,
            font=("Segoe UI", 9),
            cursor="hand2",
            state=state,
        )
        self._flat_buttons.append((btn, role, bg or "", fg or ""))
        return btn

    def _make_flat_entry(self, parent: tk.Widget, textvariable: tk.StringVar, font=("Consolas", 9)) -> tk.Entry:
        t = self.theme
        ent = tk.Entry(
            parent,
            textvariable=textvariable,
            font=font,
            bg=t["panel_bg"],
            fg=t["text_primary"],
            insertbackground=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
            highlightcolor=t["selection_bg"],
        )
        self._flat_entries.append(ent)
        return ent

    def _build_ui(self) -> None:
        t = self.theme

        # 1. Main File Toolbar (Left: repo label | Center: Theme | Right: actions)
        top_bar = tk.Frame(self.root, bg=t["surface_bg"])
        top_bar.pack(fill=tk.X, padx=10, pady=(8, 4))
        self._surface_frames.append(top_bar)
        top_bar.columnconfigure(0, weight=1)
        top_bar.columnconfigure(1, weight=0)
        top_bar.columnconfigure(2, weight=1)

        self.repo_label = tk.Label(
            top_bar, text="No project folder open", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["surface_bg"], fg=t["text_primary"]
        )
        self.repo_label.grid(row=0, column=0, sticky="ew")
        self._surface_labels.append(self.repo_label)

        theme_center = tk.Frame(top_bar, bg=t["surface_bg"])
        theme_center.grid(row=0, column=1, padx=12)
        self._surface_frames.append(theme_center)

        theme_lbl = tk.Label(theme_center, text="Theme:", font=("Segoe UI", 9), bg=t["surface_bg"], fg=t["text_muted"])
        theme_lbl.pack(side=tk.LEFT, padx=(0, 4))
        self._muted_labels.append(theme_lbl)

        self.theme_var = tk.StringVar(value=self.current_theme_name)
        self.theme_combo = ttk.Combobox(
            theme_center,
            textvariable=self.theme_var,
            values=list(THEMES.keys()),
            state="readonly",
            width=16,
        )
        self.theme_combo.pack(side=tk.LEFT)
        self.theme_combo.bind("<<ComboboxSelected>>", lambda _e: self.apply_theme(self.theme_var.get(), persist=True))

        top_right = tk.Frame(top_bar, bg=t["surface_bg"])
        top_right.grid(row=0, column=2, sticky="e")
        self._surface_frames.append(top_right)

        self._make_flat_button(top_right, "Open Folder", self.open_repo_dialog).pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(top_right, "New Project", self.create_project_dialog).pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(top_right, "Save (Ctrl+S)", self.save_current_file).pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(top_right, "Save All", self.save_all_dirty).pack(side=tk.RIGHT, padx=3)

        # 2. Virtual Environment Toolbar
        env_bar = tk.Frame(self.root, bg=t["surface_bg"])
        env_bar.pack(fill=tk.X, padx=10, pady=(0, 4))
        self._surface_frames.append(env_bar)

        self.env_label = tk.Label(env_bar, text="", anchor="w", font=("Consolas", 9), bg=t["surface_bg"], fg=t["text_muted"])
        self.env_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._muted_labels.append(self.env_label)

        self.create_venv_btn = self._make_flat_button(env_bar, "Create .venv", self.create_repo_venv)
        self.create_venv_btn.pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(env_bar, "Choose Python", self.choose_python_dialog).pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(env_bar, "Select Venv Folder", self.choose_venv_folder_dialog).pack(side=tk.RIGHT, padx=3)
        self._make_flat_button(
            env_bar, "Detect Venv", lambda: self.detect_repo_venv(prefer_saved=False)
        ).pack(side=tk.RIGHT, padx=3)

        # 3. Execution Toolbar
        exec_bar = tk.Frame(self.root, bg=t["exec_bg"], relief=tk.FLAT, bd=0, highlightthickness=0)
        exec_bar.pack(fill=tk.X, padx=10, pady=(0, 6))
        self.exec_bar = exec_bar

        self.step_status_label = tk.Label(
            exec_bar,
            text="Cursor: Ln 1, Col 0 | Step: 1",
            anchor="w",
            font=("Consolas", 9),
            bg=t["exec_bg"],
            fg=t["text_primary"],
        )
        self.step_status_label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 6), pady=5)

        self.run_file_btn = self._make_flat_button(
            exec_bar,
            "Run File (F5)",
            self.run_active_file,
            role="primary",
        )
        self.run_file_btn.pack(side=tk.RIGHT, padx=(4, 8), pady=4)

        self.stop_run_btn = self._make_flat_button(
            exec_bar,
            "Stop",
            self.stop_running_file,
            role="stop",
            state=tk.DISABLED,
        )
        self.stop_run_btn.pack(side=tk.RIGHT, padx=3, pady=4)

        for label, cmd in [
            ("Reset Kernel", self.reset_session),
            ("Run Cell (Ctrl+Enter)", lambda: self.run_current_cell(advance=False)),
            ("Run Selection (F9)", self.run_selected_lines),
        ]:
            self._make_flat_button(exec_bar, label, cmd, role="exec").pack(side=tk.RIGHT, padx=3, pady=4)

        # Main 3-column Layout: Left (Files + Find in Files) | Center (Editor) | Right (Notebook)
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        # --- LEFT PANE: Files (top) + Find in Files (middle) ---
        left_sidebar = tk.Frame(main_pane, width=270, bg=t["surface_bg"])
        self._surface_frames.append(left_sidebar)
        left_split = ttk.PanedWindow(left_sidebar, orient=tk.VERTICAL)
        left_split.pack(fill=tk.BOTH, expand=True)

        files_section = tk.Frame(left_split, bg=t["surface_bg"])
        self._surface_frames.append(files_section)
        files_lbl = tk.Label(
            files_section, text="Files", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["surface_bg"], fg=t["text_primary"]
        )
        files_lbl.pack(fill=tk.X, pady=(0, 4))
        self._surface_labels.append(files_lbl)
        self.tree = ttk.Treeview(files_section, show="tree", height=12)
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._on_tree_right_click)
        self.tree.bind("<Button-2>", self._on_tree_right_click)
        left_split.add(files_section, weight=3)

        self.files_menu = tk.Menu(self.tree, tearoff=0, bg=t["panel_bg"], fg=t["text_primary"], bd=0, relief=tk.FLAT)
        self._menus.append(self.files_menu)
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

        search_section = tk.Frame(left_split, bg=t["surface_bg"])
        self._surface_frames.append(search_section)
        search_lbl = tk.Label(
            search_section, text="Find in Files", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["surface_bg"], fg=t["text_primary"]
        )
        search_lbl.pack(fill=tk.X, pady=(8, 4))
        self._surface_labels.append(search_lbl)
        search_row = tk.Frame(search_section, bg=t["surface_bg"])
        search_row.pack(fill=tk.X, pady=(0, 4))
        self._surface_frames.append(search_row)

        self.search_var = tk.StringVar()
        search_entry = self._make_flat_entry(search_row, self.search_var)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
        search_entry.bind("<Return>", lambda _e: self.search_in_repo())
        self._make_flat_button(search_row, "Find", self.search_in_repo, padx=8, pady=3).pack(
            side=tk.LEFT, padx=(6, 0)
        )

        self.search_results = tk.Listbox(
            search_section,
            height=7,
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
            selectbackground=t["selection_bg"],
            selectforeground=t["selection_fg"],
        )
        self.search_results.pack(fill=tk.BOTH, expand=True)
        self.search_results.bind("<Double-1>", self._on_search_result_double_click)
        self._listboxes.append(self.search_results)
        left_split.add(search_section, weight=2)

        left_footer = tk.Frame(left_sidebar, height=12, bg=t["surface_bg"])
        left_footer.pack(fill=tk.X)
        self._surface_frames.append(left_footer)

        main_pane.add(left_sidebar, weight=1)

        # --- CENTER PANE: Multi-tab Editor with H & V Scrollbars + Aligned Line Numbers ---
        editor_container = tk.Frame(main_pane, bg=t["panel_bg"])
        self._panel_frames.append(editor_container)
        self.tab_bar = tk.Frame(editor_container, bg=t["subtle_bg"])
        self.tab_bar.pack(fill=tk.X)

        # Find & Replace bar (hidden until toggled via menu/button; no 'f'/'F' key interception)
        self._build_find_bar(editor_container)

        editor_body = tk.Frame(editor_container, bg=t["panel_bg"])
        editor_body.pack(fill=tk.BOTH, expand=True)
        self._editor_body = editor_body
        self._panel_frames.append(editor_body)

        self.line_numbers = tk.Text(
            editor_body,
            width=5,
            padx=6,
            pady=4,
            spacing1=0,
            spacing3=0,
            font=("Consolas", 11),
            bg=t["subtle_bg"],
            fg=t["text_muted"],
            bd=0,
            relief=tk.FLAT,
            highlightthickness=0,
            state=tk.DISABLED,
            takefocus=0,
            wrap=tk.NONE,
            cursor="arrow",
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")

        self.editor = tk.Text(
            editor_body,
            font=("Consolas", 11),
            padx=4,
            pady=4,
            spacing1=0,
            spacing3=0,
            bg=t["panel_bg"],
            fg=t["text_primary"],
            insertbackground=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            undo=True,
            wrap=tk.NONE,
        )
        editor_vsb = ttk.Scrollbar(editor_body, orient=tk.VERTICAL, command=self._on_editor_vsb)
        editor_hsb = ttk.Scrollbar(editor_body, orient=tk.HORIZONTAL, command=self.editor.xview)
        self.editor.configure(yscrollcommand=self._on_editor_yscroll, xscrollcommand=editor_hsb.set)
        self.line_numbers.configure(yscrollcommand=self._on_line_numbers_yscroll)

        self.editor.grid(row=0, column=1, sticky="nsew")
        editor_vsb.grid(row=0, column=2, sticky="ns")
        editor_hsb.grid(row=1, column=1, sticky="ew")
        editor_body.rowconfigure(0, weight=1)
        editor_body.columnconfigure(1, weight=1)

        # Editor right-click context menu
        self.editor_menu = tk.Menu(self.editor, tearoff=0, bg=t["panel_bg"], fg=t["text_primary"], bd=0, relief=tk.FLAT)
        self._menus.append(self.editor_menu)
        self.editor_menu.add_command(label="Select All", command=self.editor_select_all)
        self.editor_menu.add_command(label="Find in File...", command=self.open_find_bar)
        self.editor_menu.add_command(label="Replace in File...", command=self.open_replace_bar)
        self.editor_menu.add_separator()
        self.editor_menu.add_command(label="Cut", command=self.editor_cut)
        self.editor_menu.add_command(label="Copy", command=self.editor_copy)
        self.editor_menu.add_command(label="Paste", command=self.editor_paste)
        self.editor_menu.add_separator()
        self.editor_menu.add_command(label="Toggle Comment", command=self.toggle_comment_selection)

        self.editor.tag_configure("sel", background=t["selection_bg"], foreground=t["selection_fg"])
        self.editor.tag_configure("step_highlight", background=t["step_highlight_bg"], foreground=t["step_highlight_fg"])
        self.editor.tag_configure("cell_highlight", background=t["cell_highlight_bg"])
        self.editor.tag_configure("find_match", background=t["find_match_bg"], foreground=t["find_match_fg"])
        self.editor.tag_configure("current_find_match", background=t["current_find_bg"], foreground=t["current_find_fg"])
        self._configure_syntax_tags()
        self.editor.tag_raise("sel")

        self.editor.bind("<<Modified>>", self._on_editor_modified)
        self.editor.bind("<ButtonRelease-1>", self._on_editor_click)
        self.editor.bind("<Button-3>", self._on_editor_right_click)
        self.editor.bind("<Button-2>", self._on_editor_right_click)
        self.editor.bind("<KeyRelease>", self._on_editor_key_release)
        self.editor.bind("<KeyPress>", self._on_editor_key_press)
        self.editor.bind("<BackSpace>", self._handle_backspace_key)
        self.editor.bind("<FocusOut>", lambda _e: self.root.after(160, self._check_autocomplete_focus))
        self.editor.bind("<Control-Return>", lambda _e: self._handle_ctrl_enter())
        self.editor.bind("<Shift-Return>", lambda _e: self._handle_shift_enter())
        self.editor.bind("<Control-slash>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Control-question>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Command-slash>", lambda _e: self.toggle_comment_selection())
        self.editor.bind("<Tab>", self._handle_tab_key)
        self.editor.bind("<Shift-Tab>", self._handle_shift_tab_key)
        self.editor.bind("<ISO_Left_Tab>", self._handle_shift_tab_key)
        self.editor.bind("<Return>", self._handle_return_key)
        self.editor.bind("<Configure>", lambda _e: self._sync_line_numbers())
        self.editor.bind("<MouseWheel>", lambda _e: self.root.after_idle(self._sync_line_numbers))
        self.editor.bind("<Button-4>", lambda _e: self.root.after_idle(self._sync_line_numbers))
        self.editor.bind("<Button-5>", lambda _e: self.root.after_idle(self._sync_line_numbers))
        main_pane.add(editor_container, weight=3)

        # --- RIGHT PANE: Notebook Tabs ---
        # (i) Variable Explorer & Help | (ii) Git Console | (iii) Python Console (Eval)
        right_notebook = ttk.Notebook(main_pane, width=410)
        main_pane.add(right_notebook, weight=2)
        self.right_notebook = right_notebook

        # Tab (i): Variable Explorer & Help / Inspector
        var_help_tab = tk.Frame(right_notebook, bg=t["panel_bg"])
        right_notebook.add(var_help_tab, text="Variable Explorer & Help")
        self._panel_frames.append(var_help_tab)

        var_help_split = ttk.PanedWindow(var_help_tab, orient=tk.VERTICAL)
        var_help_split.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        var_section = tk.Frame(var_help_split, bg=t["panel_bg"])
        self._panel_frames.append(var_section)
        exp_top = tk.Frame(var_section, bg=t["panel_bg"])
        exp_top.pack(fill=tk.X, padx=4, pady=(4, 2))
        self._panel_frames.append(exp_top)
        exp_lbl = tk.Label(exp_top, text="Inspect var / df / expr:", anchor="w", bg=t["panel_bg"], fg=t["text_primary"])
        exp_lbl.pack(side=tk.LEFT)
        self._panel_labels.append(exp_lbl)
        self._make_flat_button(exp_top, "Refresh", self.refresh_session_vars, padx=8, pady=2).pack(side=tk.RIGHT)

        exp_input_row = tk.Frame(var_section, bg=t["panel_bg"])
        exp_input_row.pack(fill=tk.X, padx=4, pady=(0, 4))
        self._panel_frames.append(exp_input_row)
        self.explorer_var = tk.StringVar()
        self.explorer_entry = self._make_flat_entry(exp_input_row, self.explorer_var)
        self.explorer_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)
        self.explorer_entry.bind("<Return>", lambda _e: self.inspect_explorer_expr())
        self._make_flat_button(exp_input_row, "Table", self.open_explorer_table_from_input, padx=8, pady=2).pack(
            side=tk.LEFT, padx=(4, 0)
        )
        self._make_flat_button(exp_input_row, "Print", self.inspect_explorer_expr, padx=8, pady=2).pack(
            side=tk.LEFT, padx=(3, 0)
        )

        tree_wrap = tk.Frame(var_section, bg=t["panel_bg"])
        tree_wrap.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 2))
        self._panel_frames.append(tree_wrap)

        cols = ("name", "type", "size", "value")
        self.var_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=10)
        self.var_tree.heading("name", text="Name")
        self.var_tree.heading("type", text="Type")
        self.var_tree.heading("size", text="Size")
        self.var_tree.heading("value", text="Value")

        self.var_tree.column("name", width=90, anchor="w")
        self.var_tree.column("type", width=105, anchor="w")
        self.var_tree.column("size", width=70, anchor="w")
        self.var_tree.column("value", width=135, anchor="w")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.var_tree.yview)
        self.var_tree.configure(yscrollcommand=vsb.set)
        self.var_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.var_tree.bind("<Double-1>", self._on_var_tree_double_click)

        var_tip = tk.Label(
            var_section,
            text="Tip: Double-click a DataFrame, array, dict, or list to open Table Viewer.",
            anchor="w",
            font=("Segoe UI", 8),
            bg=t["panel_bg"],
            fg=t["text_muted"],
        )
        var_tip.pack(fill=tk.X, padx=4, pady=(0, 4))
        self._muted_labels.append(var_tip)
        var_help_split.add(var_section, weight=3)

        help_section = tk.Frame(var_help_split, bg=t["panel_bg"])
        self._panel_frames.append(help_section)
        help_lbl = tk.Label(
            help_section, text="Help / Inspector", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["panel_bg"], fg=t["text_primary"]
        )
        help_lbl.pack(fill=tk.X, padx=4, pady=(4, 2))
        self._panel_labels.append(help_lbl)

        help_top = tk.Frame(help_section, bg=t["panel_bg"])
        help_top.pack(fill=tk.X, padx=4, pady=(0, 4))
        self._panel_frames.append(help_top)
        self.doc_symbol_var = tk.StringVar()
        doc_entry = self._make_flat_entry(help_top, self.doc_symbol_var)
        doc_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)
        doc_entry.bind("<Return>", lambda _e: self.lookup_doc_symbol(self.doc_symbol_var.get()))
        self._make_flat_button(
            help_top, "Docs", lambda: self.lookup_doc_symbol(self.doc_symbol_var.get()), padx=8, pady=2
        ).pack(side=tk.LEFT, padx=(4, 0))

        self.help_text = scrolledtext.ScrolledText(
            help_section,
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
            state=tk.DISABLED,
            wrap=tk.WORD,
        )
        self.help_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self._scrolled_texts.append(self.help_text)
        var_help_split.add(help_section, weight=2)
        self.help_tab = var_help_tab

        # Tab (ii): Git Console
        git_tab = tk.Frame(right_notebook, bg=t["panel_bg"])
        right_notebook.add(git_tab, text="Git Console")
        self._panel_frames.append(git_tab)

        git_header = tk.Frame(git_tab, bg=t["panel_bg"])
        git_header.pack(fill=tk.X, padx=8, pady=(8, 4))
        self._panel_frames.append(git_header)
        git_lbl = tk.Label(git_header, text="Git Console", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["panel_bg"], fg=t["text_primary"])
        git_lbl.pack(side=tk.LEFT)
        self._panel_labels.append(git_lbl)
        self._make_flat_button(git_header, "Clear", self.clear_git_output, padx=8, pady=2).pack(side=tk.RIGHT)

        git_cmd_row = tk.Frame(git_tab, bg=t["panel_bg"])
        git_cmd_row.pack(fill=tk.X, padx=8, pady=(0, 6))
        self._panel_frames.append(git_cmd_row)
        git_prefix = tk.Label(git_cmd_row, text="$ git", font=("Consolas", 9, "bold"), bg=t["panel_bg"], fg=t["text_muted"])
        git_prefix.pack(side=tk.LEFT, padx=(0, 6))
        self._muted_labels.append(git_prefix)
        self.git_cmd_var = tk.StringVar()
        self.git_cmd_entry = self._make_flat_entry(git_cmd_row, self.git_cmd_var)
        self.git_cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
        self.git_cmd_entry.bind("<Return>", lambda _e: self.run_git_console_command())
        self.git_cmd_entry.bind("<Up>", self._on_git_cmd_history_up)
        self.git_cmd_entry.bind("<Down>", self._on_git_cmd_history_down)
        self.git_run_btn = self._make_flat_button(git_cmd_row, "Run", self.run_git_console_command, padx=10, pady=3)
        self.git_run_btn.pack(side=tk.LEFT, padx=(6, 0))

        self.git_output = scrolledtext.ScrolledText(
            git_tab,
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
            state=tk.DISABLED,
            wrap=tk.WORD,
        )
        self.git_output.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self._scrolled_texts.append(self.git_output)

        # Tab (iii): Python Console (Eval)
        eval_tab = tk.Frame(right_notebook, bg=t["panel_bg"])
        right_notebook.add(eval_tab, text="Python Console (Eval)")
        self._panel_frames.append(eval_tab)

        eval_header = tk.Frame(eval_tab, bg=t["panel_bg"])
        eval_header.pack(fill=tk.X, padx=8, pady=(8, 4))
        self._panel_frames.append(eval_header)
        eval_lbl = tk.Label(
            eval_header,
            text="Python Console (Eval)",
            anchor="w",
            font=("Segoe UI", 9, "bold"),
            bg=t["panel_bg"],
            fg=t["text_primary"],
        )
        eval_lbl.pack(side=tk.LEFT)
        self._panel_labels.append(eval_lbl)
        self._make_flat_button(eval_header, "Clear", self.clear_eval_output, padx=8, pady=2).pack(side=tk.RIGHT)

        repl_row = tk.Frame(eval_tab, bg=t["panel_bg"])
        repl_row.pack(fill=tk.X, padx=8, pady=(0, 6))
        self._panel_frames.append(repl_row)
        repl_prefix = tk.Label(repl_row, text=">>>", font=("Consolas", 10, "bold"), bg=t["panel_bg"], fg=t["text_primary"])
        repl_prefix.pack(side=tk.LEFT, padx=(0, 6))
        self._panel_labels.append(repl_prefix)
        self.repl_var = tk.StringVar()
        self.repl_entry = self._make_flat_entry(repl_row, self.repl_var, font=("Consolas", 10))
        self.repl_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
        self.repl_entry.bind("<Return>", lambda _e: self.run_repl_command())
        self.repl_entry.bind("<Up>", self._on_repl_history_up)
        self.repl_entry.bind("<Down>", self._on_repl_history_down)
        self._make_flat_button(repl_row, "Eval", self.run_repl_command, padx=10, pady=3).pack(side=tk.LEFT, padx=(6, 0))

        self.eval_output = scrolledtext.ScrolledText(
            eval_tab,
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
            state=tk.DISABLED,
            wrap=tk.WORD,
        )
        self.eval_output.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self._scrolled_texts.append(self.eval_output)

        self._sync_line_numbers()

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F5>", lambda _e: self.run_active_file())
        self.root.bind("<F9>", lambda _e: self.run_selected_lines())
        self.root.bind("<F10>", lambda _e: self.step_next_line())
        self.root.bind("<Control-i>", lambda _e: self.inspect_symbol_at_cursor())
        self.root.bind("<Control-s>", lambda _e: self.save_current_file())
        self.root.bind("<Command-s>", lambda _e: self.save_current_file())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # --- Editor Context Menu Actions ---
    def _on_editor_right_click(self, event: tk.Event) -> str:
        self._close_autocomplete()
        self.editor.focus_set()
        has_sel = bool(self.editor.tag_ranges("sel"))
        has_clipboard = False
        try:
            has_clipboard = bool(self.root.clipboard_get())
        except tk.TclError:
            has_clipboard = False

        sel_state = tk.NORMAL if has_sel else tk.DISABLED
        paste_state = tk.NORMAL if has_clipboard else tk.DISABLED
        self.editor_menu.entryconfigure("Cut", state=sel_state)
        self.editor_menu.entryconfigure("Copy", state=sel_state)
        self.editor_menu.entryconfigure("Paste", state=paste_state)
        try:
            self.editor_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.editor_menu.grab_release()
        return "break"

    def editor_select_all(self) -> None:
        self.editor.tag_add("sel", "1.0", "end-1c")
        self.editor.mark_set(tk.INSERT, "end-1c")
        self.editor.see(tk.INSERT)

    def editor_cut(self) -> None:
        if not self.editor.tag_ranges("sel"):
            return
        self.editor.event_generate("<<Cut>>")
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)

    def editor_copy(self) -> None:
        if not self.editor.tag_ranges("sel"):
            return
        self.editor.event_generate("<<Copy>>")

    def editor_paste(self) -> None:
        self._close_autocomplete()
        self.editor.event_generate("<<Paste>>")
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)

    # --- Line Numbers Gutter ---
    def _on_editor_vsb(self, *args) -> None:
        self.editor.yview(*args)
        self._sync_line_numbers()

    def _on_editor_yscroll(self, first: str, last: str) -> None:
        for child in self._editor_body.winfo_children():
            if isinstance(child, ttk.Scrollbar) and str(child.cget("orient")) == tk.VERTICAL:
                child.set(first, last)
                break
        self._sync_line_numbers()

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

        top_idx = self.editor.index("@0,0")
        top_line = top_idx.split(".")[0]
        editor_dline = self.editor.dlineinfo(f"{top_line}.0")
        gutter_dline = self.line_numbers.dlineinfo(f"{top_line}.0")
        if editor_dline and gutter_dline and editor_dline[1] != gutter_dline[1]:
            delta = gutter_dline[1] - editor_dline[1]
            if abs(delta) < editor_dline[3]:
                self.line_numbers.yview_scroll(1 if delta > 0 else -1, "pixels")

    # --- 4-Space Indentation, Auto-Close & Ctrl+/ Comment Toggle ---
    def _handle_backspace_key(self, _event=None) -> str | None:
        if self.editor.tag_ranges("sel"):
            return None
        prev2 = self.editor.get(f"{tk.INSERT}-2c", tk.INSERT)
        next3 = self.editor.get(tk.INSERT, f"{tk.INSERT}+3c")
        if prev2 in ("''", '""') and next3 == (prev2[0] * 3):
            self.editor.delete(f"{tk.INSERT}-2c", f"{tk.INSERT}+3c")
            self._on_cursor_moved()
            self._schedule_syntax_highlighting(delay_ms=20)
            return "break"

        prev_char = self.editor.get(f"{tk.INSERT}-1c", tk.INSERT)
        next_char = self.editor.get(tk.INSERT, f"{tk.INSERT}+1c")
        if prev_char in AUTO_CLOSE_PAIRS and AUTO_CLOSE_PAIRS[prev_char] == next_char:
            self.editor.delete(f"{tk.INSERT}-1c", f"{tk.INSERT}+1c")
            self._on_cursor_moved()
            self._schedule_syntax_highlighting(delay_ms=20)
            return "break"
        return None

    def _handle_tab_key(self, _event=None) -> str:
        if self._ac_popup is not None and self._ac_popup.winfo_exists() and self._ac_listbox is not None:
            return self._accept_autocomplete()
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
        next_char = self.editor.get(tk.INSERT, f"{tk.INSERT}+1c")

        leading_ws_match = re.match(r"^([ \t]*)", before_cursor)
        indent = leading_ws_match.group(1) if leading_ws_match else ""
        stripped_before = before_cursor.rstrip()
        if stripped_before.endswith((":", "(", "[", "{")):
            inner_indent = indent + "    "
            if next_char in {")", "]", "}"}:
                self.editor.insert(tk.INSERT, f"\n{inner_indent}\n{indent}")
                self.editor.mark_set(tk.INSERT, f"{line_no + 1}.{len(inner_indent)}")
            else:
                self.editor.insert(tk.INSERT, "\n" + inner_indent)
        else:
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

    # --- In-Editor Find & Replace Bar (no 'f'/'F' key interception) ---
    def _build_find_bar(self, parent: tk.Frame) -> None:
        t = self.theme
        bar = tk.Frame(parent, bg=t["subtle_bg"], relief=tk.FLAT, bd=0, highlightthickness=0)

        row1 = tk.Frame(bar, bg=t["subtle_bg"])
        row1.pack(fill=tk.X, padx=6, pady=(4, 2))
        lbl = tk.Label(row1, text="Find:", font=("Segoe UI", 9, "bold"), bg=t["subtle_bg"], fg=t["text_primary"])
        lbl.pack(side=tk.LEFT, padx=(2, 4))

        entry = self._make_flat_entry(row1, self._find_var, font=("Consolas", 10))
        entry.configure(width=28)
        entry.pack(side=tk.LEFT, padx=(0, 4), ipady=2)
        entry.bind("<Return>", lambda _e: self.find_next_match())
        entry.bind("<Shift-Return>", lambda _e: self.find_prev_match())
        entry.bind("<Escape>", lambda _e: self.close_find_bar())
        self._find_var.trace_add("write", lambda *_args: self._update_find_matches(select_first=True))

        self._make_flat_button(row1, "Prev", self.find_prev_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        self._make_flat_button(row1, "Next", self.find_next_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        self._find_count_label = tk.Label(row1, text="0 matches", font=("Consolas", 9), bg=t["subtle_bg"], fg=t["text_muted"])
        self._find_count_label.pack(side=tk.LEFT, padx=6)
        self._make_flat_button(row1, "x", self.close_find_bar, padx=6, pady=2).pack(side=tk.RIGHT, padx=2)

        row2 = tk.Frame(bar, bg=t["subtle_bg"])
        row2.pack(fill=tk.X, padx=6, pady=(0, 4))
        rep_lbl = tk.Label(row2, text="Replace:", font=("Segoe UI", 9, "bold"), bg=t["subtle_bg"], fg=t["text_primary"])
        rep_lbl.pack(side=tk.LEFT, padx=(2, 4))

        rep_entry = self._make_flat_entry(row2, self._replace_var, font=("Consolas", 10))
        rep_entry.configure(width=28)
        rep_entry.pack(side=tk.LEFT, padx=(0, 4), ipady=2)
        rep_entry.bind("<Return>", lambda _e: self.replace_current_match())
        rep_entry.bind("<Escape>", lambda _e: self.close_find_bar())

        self._make_flat_button(row2, "Replace", self.replace_current_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        self._make_flat_button(row2, "Replace All", self.replace_all_matches, padx=8, pady=2).pack(side=tk.LEFT, padx=2)

        self._find_bar = bar
        self._find_entry = entry
        self._replace_entry = rep_entry

    def open_find_bar(self) -> None:
        if self._find_bar is None:
            return
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            selected_text = self.editor.get(sel_ranges[0], sel_ranges[1])
            if selected_text and "\n" not in selected_text:
                self._find_var.set(selected_text)
        if not self._find_bar.winfo_manager():
            self._find_bar.pack(fill=tk.X, before=self._editor_body)
        self._find_entry.focus_set()
        self._find_entry.select_range(0, tk.END)
        self._update_find_matches(select_first=True)

    def open_replace_bar(self) -> None:
        self.open_find_bar()
        if hasattr(self, "_replace_entry") and self._replace_entry.winfo_exists():
            self._replace_entry.focus_set()
            self._replace_entry.select_range(0, tk.END)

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

    def replace_current_match(self) -> None:
        query = self._find_var.get()
        if not query:
            return
        if not self._find_matches:
            self._update_find_matches(select_first=True)
            if not self._find_matches:
                return

        idx = self._find_idx if 0 <= self._find_idx < len(self._find_matches) else 0
        start, end = self._find_matches[idx]
        replacement = self._replace_var.get()

        self.editor.delete(start, end)
        self.editor.insert(start, replacement)
        self.editor.mark_set(tk.INSERT, f"{start}+{len(replacement)}c")
        self._sync_current_buffer()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)
        self._update_find_matches(select_first=False)
        if self._find_matches:
            self._focus_find_match(min(idx, len(self._find_matches) - 1))

    def replace_all_matches(self) -> None:
        query = self._find_var.get()
        if not query:
            return
        replacement = self._replace_var.get()
        source = self.editor.get("1.0", "end-1c")
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        new_source, count = pattern.subn(replacement, source)
        if count == 0:
            self._find_count_label.config(text="0 matches")
            return

        cur = self.editor.index(tk.INSERT)
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", new_source)
        try:
            self.editor.mark_set(tk.INSERT, cur)
        except tk.TclError:
            pass
        self._sync_current_buffer()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)
        self._update_find_matches(select_first=False)
        self._find_count_label.config(text=f"Replaced {count}")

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

        t = self.theme
        dlg = tk.Toplevel(self.root)
        dlg.title(f"Move '{target_resolved.name}'")
        dlg.geometry("420x320")
        dlg.configure(bg=t["surface_bg"])
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(
            dlg,
            text=f"Select destination folder for '{target_resolved.relative_to(repo_resolved)}':",
            anchor="w",
            wraplength=390,
            bg=t["surface_bg"],
            fg=t["text_primary"],
        ).pack(fill=tk.X, padx=10, pady=(10, 6))

        lb = tk.Listbox(
            dlg,
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_primary"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=t["border_hairline"],
        )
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

        btn_row = tk.Frame(dlg, bg=t["surface_bg"])
        btn_row.pack(fill=tk.X, padx=10, pady=10)
        self._make_flat_button(btn_row, "Cancel", dlg.destroy).pack(side=tk.RIGHT, padx=4)
        self._make_flat_button(btn_row, "Move", confirm_move, role="primary").pack(side=tk.RIGHT, padx=4)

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
        syn = self.theme["syntax"]
        self.editor.tag_configure("syn_keyword", foreground=syn["keyword"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_class", foreground=syn["class_name"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_func", foreground=syn["func_name"], font=("Consolas", 11, "bold"))
        self.editor.tag_configure("syn_lib", foreground=syn["imported_lib"])
        self.editor.tag_configure("syn_string", foreground=syn["string"])
        self.editor.tag_configure("syn_comment", foreground=syn["comment"], font=("Consolas", 11, "italic"))
        self.editor.tag_configure("syn_var", foreground=syn["variable"])
        self.editor.tag_configure("syn_error", foreground=syn["error"], underline=True)

    # def _find_undefined_and_syntax_spans(self, source: str, lines: list[str]) -> list[tuple[int, int, int]]:
    #     spans: list[tuple[int, int, int]] = []
    #     try:
    #         tree = ast.parse(source)
    #     except SyntaxError as exc:
    #         err_line = exc.lineno if exc.lineno and 1 <= exc.lineno <= len(lines) else 1
    #         line_txt = lines[err_line - 1] if lines else ""
    #         col = max(0, (exc.offset or 1) - 1)
    #         end_col = max(col + 1, min(len(line_txt), col + (exc.end_offset - exc.offset if exc.end_offset and exc.offset else 1)))
    #         if not line_txt:
    #             spans.append((err_line, 0, 1))
    #         else:
    #             spans.append((err_line, min(col, len(line_txt)), min(max(col + 1, end_col), len(line_txt))))
    #         return spans

    #     known_names: set[str] = set(BUILTIN_NAMES) | set(PYTHON_KEYWORDS)
    #     for node in ast.walk(tree):
    #         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
    #             known_names.add(node.name)
    #             for arg in (
    #                 node.args.posonlyargs
    #                 + node.args.args
    #                 + node.args.kwonlyargs
    #                 + ([node.args.vararg] if node.args.vararg else [])
    #                 + ([node.args.kwarg] if node.args.kwarg else [])
    #             ):
    #                 known_names.add(arg.arg)
    #         elif isinstance(node, ast.Import):
    #             for alias in node.names:
    #                 known_names.add(alias.asname or alias.name.split(".")[0])
    #         elif isinstance(node, ast.ImportFrom):
    #             for alias in node.names:
    #                 if alias.name != "*":
    #                     known_names.add(alias.asname or alias.name)
    #         elif isinstance(node, ast.ExceptHandler) and node.name:
    #             known_names.add(node.name)
    #         elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
    #             known_names.add(node.id)
    #         elif isinstance(node, (ast.comprehension,)):
    #             for sub in ast.walk(node.target):
    #                 if isinstance(sub, ast.Name):
    #                     known_names.add(sub.id)

    #     for node in ast.walk(tree):
    #         if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
    #             if node.id not in known_names:
    #                 ln = getattr(node, "lineno", None)
    #                 col = getattr(node, "col_offset", None)
    #                 end_col = getattr(node, "end_col_offset", None)
    #                 if ln and col is not None and 1 <= ln <= len(lines):
    #                     line_txt = lines[ln - 1]
    #                     s_col = max(0, min(col, len(line_txt)))
    #                     e_col = max(s_col + 1, min(end_col or (s_col + len(node.id)), len(line_txt)))
    #                     spans.append((ln, s_col, e_col))

    #     return spans
    
    def _find_undefined_and_syntax_spans(self, source: str, lines: list[str]) -> list[tuple[int, int, int]]:
        spans: list[tuple[int, int, int]] = []
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            err_line = exc.lineno if exc.lineno and 1 <= exc.lineno <= len(lines) else 1
            line_txt = lines[err_line - 1] if lines else ""
            col = max(0, (exc.offset or 1) - 1)
            end_col = max(
                col + 1,
                min(len(line_txt), col + (exc.end_offset - exc.offset if exc.end_offset and exc.offset else 1)),
            )
            if not line_txt:
                spans.append((err_line, 0, 1))
            else:
                spans.append((err_line, min(col, len(line_txt)), min(max(col + 1, end_col), len(line_txt))))
            return spans
    
        # Pass 1: collect module-level definitions, imports, builtins, and keywords
        module_names: set[str] = set(BUILTIN_NAMES) | set(PYTHON_KEYWORDS)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                module_names.add(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    module_names.add(alias.asname or alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name != "*":
                        module_names.add(alias.asname or alias.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                module_names.add(node.id)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                module_names.add(node.name)
    
        def _record_span(node: ast.AST) -> None:
            ln = getattr(node, "lineno", None)
            col = getattr(node, "col_offset", None)
            end_col = getattr(node, "end_col_offset", None)
            if isinstance(node, ast.Name) and ln and col is not None and 1 <= ln <= len(lines):
                line_txt = lines[ln - 1]
                s_col = max(0, min(col, len(line_txt)))
                e_col = max(s_col + 1, min(end_col or (s_col + len(node.id)), len(line_txt)))
                spans.append((ln, s_col, e_col))
    
        def _collect_target_names(target: ast.AST, scope_names: set[str]) -> None:
            for sub in ast.walk(target):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                    scope_names.add(sub.id)
    
        def _visit_block(stmts: list[ast.stmt], scopes: list[set[str]]) -> None:
            for stmt in stmts:
                _visit_node(stmt, scopes)
    
        def _visit_node(node: ast.AST, scopes: list[set[str]]) -> None:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Function name binds in current scope; defaults/decorators evaluate in outer scope
                scopes[-1].add(node.name)
                for dec in node.decorator_list:
                    _visit_node(dec, scopes)
                for default in node.args.defaults:
                    _visit_node(default, scopes)
                for kw_default in node.args.kw_defaults:
                    if kw_default is not None:
                        _visit_node(kw_default, scopes)
    
                fn_scope: set[str] = set()
                for arg in (
                    node.args.posonlyargs
                    + node.args.args
                    + node.args.kwonlyargs
                    + ([node.args.vararg] if node.args.vararg else [])
                    + ([node.args.kwarg] if node.args.kwarg else [])
                ):
                    fn_scope.add(arg.arg)
    
                _visit_block(node.body, scopes + [fn_scope])
                return
    
            if isinstance(node, ast.ClassDef):
                scopes[-1].add(node.name)
                for dec in node.decorator_list:
                    _visit_node(dec, scopes)
                for base in node.bases:
                    _visit_node(base, scopes)
                for kw in node.keywords:
                    _visit_node(kw, scopes)
    
                # Class attributes stay in class_scope; methods only see outer scopes + module_names
                class_scope: set[str] = set()
                method_visible_scopes = scopes + [class_scope]
                for stmt in node.body:
                    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        _visit_node(stmt, scopes)
                    else:
                        _visit_node(stmt, method_visible_scopes)
                return
    
            if isinstance(node, ast.Global):
                scopes[-1].update(node.names)
                module_names.update(node.names)
                return
    
            if isinstance(node, ast.Nonlocal):
                scopes[-1].update(node.names)
                if len(scopes) > 1:
                    scopes[-2].update(node.names)
                return
    
            if isinstance(node, ast.NamedExpr):
                _visit_node(node.value, scopes)
                if isinstance(node.target, ast.Name):
                    scopes[-1].add(node.target.id)
                return
    
            if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
                comp_scope: set[str] = set()
                comp_scopes = scopes + [comp_scope]
                # First generator iter is evaluated in outer scope
                if node.generators:
                    _visit_node(node.generators[0].iter, scopes)
                    _collect_target_names(node.generators[0].target, comp_scope)
                    for iff in node.generators[0].ifs:
                        _visit_node(iff, comp_scopes)
                    for gen in node.generators[1:]:
                        _visit_node(gen.iter, comp_scopes)
                        _collect_target_names(gen.target, comp_scope)
                        for iff in gen.ifs:
                            _visit_node(iff, comp_scopes)
                _visit_node(node.elt, comp_scopes)
                return
    
            if isinstance(node, ast.DictComp):
                comp_scope = set()
                comp_scopes = scopes + [comp_scope]
                if node.generators:
                    _visit_node(node.generators[0].iter, scopes)
                    _collect_target_names(node.generators[0].target, comp_scope)
                    for iff in node.generators[0].ifs:
                        _visit_node(iff, comp_scopes)
                    for gen in node.generators[1:]:
                        _visit_node(gen.iter, comp_scopes)
                        _collect_target_names(gen.target, comp_scope)
                        for iff in gen.ifs:
                            _visit_node(iff, comp_scopes)
                _visit_node(node.key, comp_scopes)
                _visit_node(node.value, comp_scopes)
                return
    
            if isinstance(node, ast.ExceptHandler):
                handler_scope = set(scopes[-1])
                if node.name:
                    handler_scope.add(node.name)
                if node.type:
                    _visit_node(node.type, scopes)
                _visit_block(node.body, scopes[:-1] + [handler_scope])
                return
    
            if isinstance(node, (ast.MatchAs, ast.MatchStar)):
                if node.name:
                    scopes[-1].add(node.name)
                if getattr(node, "pattern", None) is not None:
                    _visit_node(node.pattern, scopes)
                return
    
            if isinstance(node, ast.Assign):
                _visit_node(node.value, scopes)
                for target in node.targets:
                    _collect_target_names(target, scopes[-1])
                return
    
            if isinstance(node, ast.AnnAssign):
                if node.value is not None:
                    _visit_node(node.value, scopes)
                if isinstance(node.annotation, ast.AST):
                    _visit_node(node.annotation, scopes)
                _collect_target_names(node.target, scopes[-1])
                return
    
            if isinstance(node, ast.AugAssign):
                _visit_node(node.value, scopes)
                _collect_target_names(node.target, scopes[-1])
                return
    
            if isinstance(node, (ast.For, ast.AsyncFor)):
                _visit_node(node.iter, scopes)
                _collect_target_names(node.target, scopes[-1])
                _visit_block(node.body, scopes)
                _visit_block(node.orelse, scopes)
                return
    
            if isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    _visit_node(item.context_expr, scopes)
                    if item.optional_vars is not None:
                        _collect_target_names(item.optional_vars, scopes[-1])
                _visit_block(node.body, scopes)
                return
    
            if isinstance(node, ast.Name):
                if isinstance(node.ctx, (ast.Store, ast.Del)):
                    scopes[-1].add(node.id)
                elif isinstance(node.ctx, ast.Load):
                    in_scope = any(node.id in s for s in scopes) or (node.id in module_names)
                    if not in_scope:
                        _record_span(node)
                return
    
            for child in ast.iter_child_nodes(node):
                _visit_node(child, scopes)
    
        _visit_block(tree.body, [set()])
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

        t = self.theme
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
            popup.configure(bg=t["border_hairline"])

            lb = tk.Listbox(
                popup,
                font=("Consolas", 10),
                bg=t["panel_bg"],
                fg=t["text_primary"],
                selectbackground=t["selection_bg"],
                selectforeground=t["selection_fg"],
                relief=tk.FLAT,
                bd=0,
                highlightthickness=1,
                highlightbackground=t["border_hairline"],
                height=min(10, len(items)),
                width=32,
                exportselection=False,
                takefocus=0,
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
            label = f"{item['name']}{item.get('suffix', '')}"
            self._ac_listbox.insert(tk.END, label)
        self._ac_listbox.selection_clear(0, tk.END)
        self._ac_listbox.selection_set(0)
        self._ac_listbox.activate(0)

        self._ac_popup.geometry(f"+{x_abs}+{y_abs}")

    def _accept_autocomplete(self) -> str:
        if (
            self._ac_listbox is None
            or not self._ac_items
            or not self._ac_dot_index
        ):
            self._close_autocomplete()
            return "break"

        sel = self._ac_listbox.curselection()
        idx = sel[0] if sel else 0
        if idx < 0 or idx >= len(self._ac_items):
            idx = 0

        chosen_name = str(self._ac_items[idx].get("name", ""))
        if not chosen_name:
            self._close_autocomplete()
            return "break"

        insert_start = self.editor.index(f"{self._ac_dot_index}+1c")
        cursor_now = self.editor.index(tk.INSERT)
        if self.editor.compare(cursor_now, ">=", insert_start):
            self.editor.delete(insert_start, cursor_now)
        self.editor.insert(insert_start, chosen_name)
        self.editor.mark_set(tk.INSERT, f"{insert_start}+{len(chosen_name)}c")
        self.editor.see(tk.INSERT)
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
                self._ac_listbox.activate(nxt)
                self._ac_listbox.see(nxt)
                return "break"
            if event.keysym == "Up":
                cur = self._ac_listbox.curselection()
                prv = ((cur[0] - 1) if cur else 0) % len(self._ac_items)
                self._ac_listbox.selection_clear(0, tk.END)
                self._ac_listbox.selection_set(prv)
                self._ac_listbox.activate(prv)
                self._ac_listbox.see(prv)
                return "break"
            if event.keysym in {"Return", "KP_Enter", "Tab"}:
                return self._accept_autocomplete()

        # Ignore Control (0x4), Command/Meta (0x100000)
        if event.state & 0x4 or event.state & 0x100000:
            return None

        keysym_to_char = {
            "parenleft": "(",
            "bracketleft": "[",
            "braceleft": "{",
            "quotedbl": '"',
            "apostrophe": "'",
            "parenright": ")",
            "bracketright": "]",
            "braceright": "}",
        }
        ch = keysym_to_char.get(event.keysym) or event.char
        if ch not in AUTO_CLOSE_PAIRS and ch not in AUTO_CLOSE_CLOSERS:
            return None

        prev_char = self.editor.get(f"{tk.INSERT}-1c", tk.INSERT)
        next_char = self.editor.get(tk.INSERT, f"{tk.INSERT}+1c")
        next3 = self.editor.get(tk.INSERT, f"{tk.INSERT}+3c")

        # Triple quote completion: typing the 3rd quote inside a paired '' or ""
        if ch in {"'", '"'} and prev_char == ch and next_char == ch:
            if next3 == ch * 3:
                self.editor.mark_set(tk.INSERT, f"{tk.INSERT}+3c")
            else:
                self.editor.insert(tk.INSERT, ch * 3)
                self.editor.mark_set(tk.INSERT, f"{tk.INSERT}-2c")
            self._on_cursor_moved()
            self._schedule_syntax_highlighting(delay_ms=20)
            return "break"

        # Skip over matching closing bracket/quote
        if ch in AUTO_CLOSE_CLOSERS and next_char == ch:
            self.editor.mark_set(tk.INSERT, f"{tk.INSERT}+1c")
            self._on_cursor_moved()
            return "break"

        if ch in AUTO_CLOSE_PAIRS:
            # Avoid auto-closing apostrophe in contractions like don't
            if ch == "'" and prev_char.isalnum():
                return None
            closer = AUTO_CLOSE_PAIRS[ch]
            sel_ranges = self.editor.tag_ranges("sel")
            if sel_ranges:
                start, end = sel_ranges[0], sel_ranges[1]
                selected = self.editor.get(start, end)
                self.editor.delete(start, end)
                self.editor.insert(start, f"{ch}{selected}{closer}")
                self.editor.mark_set(tk.INSERT, f"{start}+{1 + len(selected)}c")
            else:
                self.editor.insert(tk.INSERT, f"{ch}{closer}")
                self.editor.mark_set(tk.INSERT, f"{tk.INSERT}-1c")
            self._on_cursor_moved()
            self._schedule_syntax_highlighting(delay_ms=20)
            return "break"

        return None

    def _on_editor_key_release(self, event: tk.Event) -> None:
        self._on_cursor_moved()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting()
        if event.char == ".":
            self._show_autocomplete_for_dot()
        elif self._ac_popup is not None and self._ac_popup.winfo_exists():
            if event.keysym in {
                "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                "Up", "Down", "Return", "KP_Enter", "Tab", "Escape",
            }:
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
                    **_hidden_subprocess_kwargs(),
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
        self.clear_eval_output()

    def clear_git_output(self) -> None:
        self.git_output.config(state=tk.NORMAL)
        self.git_output.delete("1.0", tk.END)
        self.git_output.config(state=tk.DISABLED)

    def append_git_output(self, text: str) -> None:
        self.git_output.config(state=tk.NORMAL)
        self.git_output.insert(tk.END, text + "\n")
        self.git_output.see(tk.END)
        self.git_output.config(state=tk.DISABLED)

    def clear_eval_output(self) -> None:
        self.eval_output.config(state=tk.NORMAL)
        self.eval_output.delete("1.0", tk.END)
        self.eval_output.config(state=tk.DISABLED)

    def append_eval_output(self, text: str) -> None:
        self.eval_output.config(state=tk.NORMAL)
        self.eval_output.insert(tk.END, text + "\n")
        self.eval_output.see(tk.END)
        self.eval_output.config(state=tk.DISABLED)

    def write_output(self, text: str) -> None:
        self.eval_output.config(state=tk.NORMAL)
        self.eval_output.delete("1.0", tk.END)
        self.eval_output.insert(tk.END, text)
        self.eval_output.config(state=tk.DISABLED)

    def append_output(self, text: str) -> None:
        self.append_eval_output(text)

    def _render_tabs(self) -> None:
        t = self.theme
        for child in self.tab_bar.winfo_children():
            child.destroy()

        for path, state in self.open_tabs.items():
            tab_frame = tk.Frame(self.tab_bar, bg=t["subtle_bg"])
            tab_frame.pack(side=tk.LEFT, padx=(0, 2), pady=2)

            is_active = path == self.current_path
            star = " *" if state["dirty"] else ""
            btn = tk.Button(
                tab_frame,
                text=f"{path.name}{star}",
                bg=t["panel_bg"] if is_active else t["subtle_bg"],
                fg=t["text_primary"] if is_active else t["text_muted"],
                activebackground=t["panel_bg"],
                activeforeground=t["text_primary"],
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                padx=10,
                pady=4,
                font=("Segoe UI", 9, "bold" if is_active else "normal"),
                cursor="hand2",
                command=lambda p=path: self.switch_to_file(p),
            )
            btn.pack(side=tk.LEFT)

            close_btn = tk.Button(
                tab_frame,
                text="x",
                bg=t["panel_bg"] if is_active else t["subtle_bg"],
                fg=t["text_muted"],
                activebackground=t["accent_active"],
                activeforeground=t["text_primary"],
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                padx=6,
                pady=4,
                font=("Segoe UI", 9),
                cursor="hand2",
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

        t = self.theme
        table = res["table"]
        columns = table["columns"]
        rows = table["rows"]

        win = tk.Toplevel(self.root)
        win.title(f"{expr} — {table['title']}")
        win.geometry("880x500")
        win.configure(bg=t["surface_bg"])

        top = tk.Frame(win, bg=t["surface_bg"])
        top.pack(fill=tk.X, padx=8, pady=6)
        tk.Label(
            top,
            text=f"Expression: {expr}   |   {table['title']} (showing up to 500 rows)",
            anchor="w",
            bg=t["surface_bg"],
            fg=t["text_primary"],
        ).pack(side=tk.LEFT)
        self._make_flat_button(top, "Refresh", lambda: [win.destroy(), self.open_table_viewer(expr)]).pack(
            side=tk.RIGHT
        )

        container = tk.Frame(win, bg=t["panel_bg"])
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

    # --- Python Console (Eval) Tab (REPL) ---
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
        formatted = self._format_session_result(f">>> {raw}", res)
        self.append_eval_output(formatted)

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
            self.append_git_output(f"Invalid Git command syntax:\n{exc}")
            return

        if not args:
            return

        if not self._git_history or self._git_history[-1] != raw_cmd:
            self._git_history.append(raw_cmd)
        self._git_history_idx = -1
        self.git_cmd_var.set("")

        reload_on_ok = args[0] in {"pull", "checkout", "switch", "merge", "rebase", "stash", "reset", "cherry-pick"}
        repo_path = self.repo_root
        self._git_busy = True
        self.git_run_btn.config(state=tk.DISABLED)
        self.append_git_output(f"$ git {' '.join(args)} ...")

        def worker() -> None:
            try:
                proc = subprocess.run(
                    ["git", *args],
                    cwd=str(repo_path),
                    capture_output=True,
                    text=True,
                    timeout=60,
                    **_hidden_subprocess_kwargs(),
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
        self.append_git_output(output_text)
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

    # --- Execution Engine (Cells, Step Line, Selection, Full File) ---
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
            self._session_proc = subprocess.Popen(
                [str(self.selected_python), "-u", "-c", SESSION_RUNNER_CODE],
                cwd=str(self.repo_root),
                env=self._build_run_env(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                **_hidden_subprocess_kwargs(),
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
                    **_hidden_subprocess_kwargs(),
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