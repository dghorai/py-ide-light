# -*- coding: utf-8 -*-
from __future__ import annotations

import builtins
import json
import keyword
import os
from pathlib import Path
import re
import subprocess

APP_DIR = Path(__file__).resolve().parent
LOG_FILE = APP_DIR / "pylaghu_error.log"
VENV_CONFIG_FILE = APP_DIR / "pylaghu_venvs.json"
THEME_CONFIG_FILE = APP_DIR / "pylaghu_theme.json"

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

DEBUGGER_RUNNER_CODE = r"""
import bdb
import io
import json
import os
import sys
import traceback

SCRIPT_PATH = os.path.abspath(sys.argv[1])
INITIAL_BREAKPOINTS = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}


def send_event(payload):
    sys.__stdout__.write(json.dumps(payload) + "\n")
    sys.__stdout__.flush()


def safe_repr(val, limit=140):
    try:
        txt = repr(val)
    except Exception as exc:
        txt = f"<repr error: {exc}>"
    return txt.replace("\n", " ")[:limit]


def summarize_mapping(mapping, limit=120):
    items = []
    for k, v in mapping.items():
        if str(k).startswith("__"):
            continue
        tname = type(v).__name__
        mod = type(v).__module__
        full_type = f"{mod}.{tname}" if mod and mod != "builtins" else tname
        size = "-"
        if hasattr(v, "shape"):
            size = str(getattr(v, "shape"))
        elif isinstance(v, (dict, list, tuple, set)):
            size = f"{len(v)}"
        items.append({
            "name": str(k),
            "type": full_type,
            "size": size,
            "value": safe_repr(v, limit=limit),
        })
    items.sort(key=lambda x: x["name"].lower())
    return items[:limit]


class StreamRedirector(io.TextIOBase):
    def __init__(self, stream_name):
        self.stream_name = stream_name

    def write(self, s):
        if s:
            send_event({"event": "output", "stream": self.stream_name, "text": s})
        return len(s)

    def flush(self):
        pass


class PyLaghuDebugger(bdb.Bdb):
    def __init__(self, breakpoints_by_file):
        super().__init__()
        self.breakpoints_by_file = {}
        self.paused = False
        self.apply_breakpoints(breakpoints_by_file)

    def apply_breakpoints(self, breakpoints_by_file):
        for fname in list(self.breaks.keys()):
            self.clear_all_file_breaks(fname)
        self.breakpoints_by_file = {}
        for fpath, lines in (breakpoints_by_file or {}).items():
            norm = os.path.abspath(fpath)
            valid_lines = sorted({int(ln) for ln in lines if int(ln) >= 1})
            self.breakpoints_by_file[norm] = valid_lines
            for ln in valid_lines:
                self.set_break(norm, ln)

    def user_line(self, frame):
        fname = os.path.abspath(frame.f_code.co_filename)
        if fname == "<string>":
            return
        self._wait_at_frame(frame, event="pause", error=None)

    def user_return(self, frame, retval):
        fname = os.path.abspath(frame.f_code.co_filename)
        if fname == SCRIPT_PATH:
            send_event({"event": "return", "file": fname, "line": frame.f_lineno, "value": safe_repr(retval)})

    def user_exception(self, frame, exc_info):
        exc_type, exc_val, tb = exc_info
        formatted = "".join(traceback.format_exception(exc_type, exc_val, tb))
        self._wait_at_frame(frame, event="exception", error=formatted)

    def _serialize_stack(self, frame):
        stack, _idx = self.get_stack(frame, None)
        frames = []
        for f, lineno in stack:
            code = f.f_code
            frames.append({
                "file": os.path.abspath(code.co_filename),
                "func": code.co_name,
                "line": int(lineno),
            })
        return frames

    def _wait_at_frame(self, frame, event, error):
        fname = os.path.abspath(frame.f_code.co_filename)
        stack = self._serialize_stack(frame)
        locals_summary = summarize_mapping(frame.f_locals)
        globals_summary = summarize_mapping(frame.f_globals)

        send_event({
            "event": event,
            "file": fname,
            "line": int(frame.f_lineno),
            "func": frame.f_code.co_name,
            "stack": stack,
            "locals": locals_summary,
            "globals": globals_summary,
            "error": error,
        })

        self.paused = True
        while True:
            raw = sys.__stdin__.readline()
            if not raw:
                self.set_quit()
                return
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except Exception:
                continue

            cmd = msg.get("cmd")
            if cmd == "set_breakpoints":
                self.apply_breakpoints(msg.get("breakpoints", {}))
            elif cmd == "step_over":
                self.paused = False
                self.set_next(frame)
                return
            elif cmd == "step_into":
                self.paused = False
                self.set_step()
                return
            elif cmd == "step_out":
                self.paused = False
                self.set_return(frame)
                return
            elif cmd == "continue":
                self.paused = False
                self.set_continue()
                return
            elif cmd == "eval":
                expr = msg.get("expr", "")
                try:
                    val = eval(expr, frame.f_globals, frame.f_locals)
                    send_event({"event": "eval_result", "ok": True, "expr": expr, "value": safe_repr(val, 500)})
                except Exception as exc:
                    send_event({"event": "eval_result", "ok": False, "expr": expr, "error": str(exc)})
            elif cmd == "stop":
                self.paused = False
                self.set_quit()
                return


def main():
    sys.stdout = StreamRedirector("stdout")
    sys.stderr = StreamRedirector("stderr")

    script_dir = os.path.dirname(SCRIPT_PATH)
    if script_dir and script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    debugger = PyLaghuDebugger(INITIAL_BREAKPOINTS)
    with open(SCRIPT_PATH, "r", encoding="utf-8") as f:
        source = f.read()

    globs = {
        "__name__": "__main__",
        "__file__": SCRIPT_PATH,
        "__package__": None,
    }
    code_obj = compile(source, SCRIPT_PATH, "exec")

    exit_code = 0
    fatal_error = None
    try:
        debugger.run(code_obj, globals=globs, locals=globs)
    except bdb.BdbQuit:
        exit_code = 0
    except Exception:
        exit_code = 1
        fatal_error = traceback.format_exc()

    send_event({"event": "exit", "code": exit_code, "error": fatal_error})


if __name__ == "__main__":
    main()
"""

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
DEDENT_EXIT_KEYWORDS = {"return", "pass", "break", "continue", "raise"}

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