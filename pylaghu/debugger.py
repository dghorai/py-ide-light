# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from .consts import _hidden_subprocess_kwargs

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


class CodeDebugger:
    def _init_debugger_state(self) -> None:
        self._breakpoints: dict[Path, set[int]] = {}
        self._dbg_proc: subprocess.Popen[str] | None = None
        self._dbg_reader_thread: threading.Thread | None = None
        self._dbg_active: bool = False
        self._dbg_paused: bool = False
        self._dbg_current_file: Path | None = None
        self._dbg_current_line: int | None = None
        self._dbg_stack_frames: list[dict] = []

        self.dbg_tab: tk.Frame | None = None
        self.dbg_stack_tree: ttk.Treeview | None = None
        self.dbg_locals_tree: ttk.Treeview | None = None
        self.dbg_output: scrolledtext.ScrolledText | None = None
        self.dbg_eval_var: tk.StringVar | None = None
        self.dbg_status_label: tk.Label | None = None
        self._dbg_buttons: dict[str, tk.Button] = {}
    
    def _ensure_debugger_state(self) -> None:
        if not hasattr(self, "_dbg_buttons"):
            self._init_debugger_state()        

    def _build_debugger_tab(self, notebook: ttk.Notebook) -> None:
        self._ensure_debugger_state()
        t = self.theme
        tab = tk.Frame(notebook, bg=t["panel_bg"])
        notebook.add(tab, text="Debug")
        self.dbg_tab = tab
        self._panel_frames.append(tab)

        ctrl = tk.Frame(tab, bg=t["exec_bg"])
        ctrl.pack(fill=tk.X, padx=6, pady=(6, 4))

        specs = [
            ("start", "Debug", self.start_debugger, "primary"),
            ("continue", "Continue", self.dbg_continue, "exec"),
            ("step_over", "Step Over", self.dbg_step_over, "exec"),
            ("step_into", "Step Into", self.dbg_step_into, "exec"),
            ("step_out", "Step Out", self.dbg_step_out, "exec"),
            ("stop", "Stop", self.stop_debugger, "stop"),
        ]
        for key, label, cmd, role in specs:
            btn = self._make_flat_button(ctrl, label, cmd, role=role, padx=7, pady=3)
            btn.pack(side=tk.LEFT, padx=2, pady=3)
            self._dbg_buttons[key] = btn

        self.dbg_status_label = tk.Label(
            tab,
            text="Debugger: Idle (click line numbers to toggle breakpoints)",
            anchor="w",
            font=("Consolas", 9),
            bg=t["panel_bg"],
            fg=t["text_muted"],
        )
        self.dbg_status_label.pack(fill=tk.X, padx=8, pady=(0, 4))
        self._muted_labels.append(self.dbg_status_label)

        split = ttk.PanedWindow(tab, orient=tk.VERTICAL)
        split.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        # Call Stack
        stack_frame = tk.Frame(split, bg=t["panel_bg"])
        stack_lbl = tk.Label(stack_frame, text="Call Stack", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["panel_bg"], fg=t["text_primary"])
        stack_lbl.pack(fill=tk.X, padx=2, pady=(2, 2))
        self._panel_labels.append(stack_lbl)

        self.dbg_stack_tree = ttk.Treeview(stack_frame, columns=("func", "file", "line"), show="headings", height=5)
        self.dbg_stack_tree.heading("func", text="Function")
        self.dbg_stack_tree.heading("file", text="File")
        self.dbg_stack_tree.heading("line", text="Line")
        self.dbg_stack_tree.column("func", width=120, anchor="w")
        self.dbg_stack_tree.column("file", width=180, anchor="w")
        self.dbg_stack_tree.column("line", width=60, anchor="e")
        self.dbg_stack_tree.pack(fill=tk.BOTH, expand=True)
        self.dbg_stack_tree.bind("<<TreeviewSelect>>", self._on_dbg_stack_select)
        split.add(stack_frame, weight=1)

        # Locals (live frame state)
        locals_frame = tk.Frame(split, bg=t["panel_bg"])
        loc_lbl = tk.Label(locals_frame, text="Frame Locals", anchor="w", font=("Segoe UI", 9, "bold"), bg=t["panel_bg"], fg=t["text_primary"])
        loc_lbl.pack(fill=tk.X, padx=2, pady=(4, 2))
        self._panel_labels.append(loc_lbl)

        self.dbg_locals_tree = ttk.Treeview(locals_frame, columns=("name", "type", "size", "value"), show="headings", height=7)
        for col, w in (("name", 95), ("type", 105), ("size", 60), ("value", 150)):
            self.dbg_locals_tree.heading(col, text=col.title())
            self.dbg_locals_tree.column(col, width=w, anchor="w")
        self.dbg_locals_tree.pack(fill=tk.BOTH, expand=True)
        split.add(locals_frame, weight=2)

        # Watch / Eval + Output
        io_frame = tk.Frame(split, bg=t["panel_bg"])
        watch_row = tk.Frame(io_frame, bg=t["panel_bg"])
        watch_row.pack(fill=tk.X, pady=(4, 3))
        self.dbg_eval_var = tk.StringVar()
        watch_entry = self._make_flat_entry(watch_row, self.dbg_eval_var)
        watch_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)
        watch_entry.bind("<Return>", lambda _e: self.dbg_eval_expr())
        self._make_flat_button(watch_row, "Watch", self.dbg_eval_expr, padx=8, pady=2).pack(side=tk.LEFT, padx=(4, 0))

        self.dbg_output = scrolledtext.ScrolledText(
            io_frame,
            height=6,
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
        self.dbg_output.pack(fill=tk.BOTH, expand=True)
        self._scrolled_texts.append(self.dbg_output)
        split.add(io_frame, weight=1)

        self._sync_dbg_buttons()

    def _sync_dbg_buttons(self) -> None:
        btns = getattr(self, "_dbg_buttons", None)
        if not btns:
            return
        start_btn = btns.get("start")
        if start_btn and start_btn.winfo_exists():
            start_btn.config(state=tk.DISABLED if self._dbg_active else tk.NORMAL)
        paused_state = tk.NORMAL if (self._dbg_active and self._dbg_paused) else tk.DISABLED
        for key in ("continue", "step_over", "step_into", "step_out"):
            btn = btns.get(key)
            if btn and btn.winfo_exists():
                btn.config(state=paused_state)
        stop_btn = btns.get("stop")
        if stop_btn and stop_btn.winfo_exists():
            stop_btn.config(state=tk.NORMAL if self._dbg_active else tk.DISABLED)

    def _append_dbg_output(self, text: str) -> None:
        if self.dbg_output is None or not self.dbg_output.winfo_exists():
            return
        self.dbg_output.config(state=tk.NORMAL)
        self.dbg_output.insert(tk.END, text)
        self.dbg_output.see(tk.END)
        self.dbg_output.config(state=tk.DISABLED)

    # --- Breakpoints (gutter clicks, zero source modification) ---
    def toggle_breakpoint(self, path: Path | None, line_no: int) -> None:
        if path is None or line_no < 1:
            return
        key = path.resolve()
        lines = self._breakpoints.setdefault(key, set())
        if line_no in lines:
            lines.remove(line_no)
            if not lines:
                self._breakpoints.pop(key, None)
        else:
            lines.add(line_no)
        self._render_breakpoints_in_gutter()
        self._push_breakpoints_to_runner()

    # def on_line_numbers_click(self, event: tk.Event) -> str | None:
    #     if self.current_path is None:
    #         return None
    #     idx = self.line_numbers.index(f"@{event.x},{event.y}")
    #     line_no = int(idx.split(".")[0])
    #     self.toggle_breakpoint(self.current_path, line_no)
    #     return "break"
    
    def on_line_numbers_click(self, event: tk.Event) -> str | None:
        if self.current_path is None or not hasattr(self, "line_numbers") or not self.line_numbers.winfo_exists():
            return None
        idx = self.line_numbers.index(f"@{event.x},{event.y}")
        line_no = int(idx.split(".")[0])
        self.toggle_breakpoint(self.current_path, line_no)
        return "break"

    def _render_breakpoints_in_gutter(self) -> None:
        if not hasattr(self, "line_numbers") or not self.line_numbers.winfo_exists():
            return
        self.line_numbers.tag_remove("breakpoint", "1.0", tk.END)
        if self.current_path is None:
            return
        lines = self._breakpoints.get(self.current_path.resolve(), set())
        total = int(self.line_numbers.index("end-1c").split(".")[0])
        for ln in sorted(lines):
            if 1 <= ln <= total:
                self.line_numbers.tag_add("breakpoint", f"{ln}.0", f"{ln}.end")
        self.line_numbers.tag_configure("breakpoint", background="#7f1d1d", foreground="#fecaca")

    def _serialized_breakpoints(self) -> dict[str, list[int]]:
        return {str(p): sorted(lines) for p, lines in self._breakpoints.items() if lines}

    def _push_breakpoints_to_runner(self) -> None:
        if self._dbg_active and self._dbg_paused:
            self._send_dbg_cmd({"cmd": "set_breakpoints", "breakpoints": self._serialized_breakpoints()})

    # --- Debugger lifecycle & stepping ---
    def start_debugger(self) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return
        if not self.current_path or self.current_path.suffix != ".py":
            messagebox.showwarning("Select a Python Script", "Open a .py file to debug.")
            return
        if not self.selected_python.is_file():
            messagebox.showerror("Missing Interpreter", f"Interpreter not found:\n{self.selected_python}")
            return
        if self._dbg_active:
            return

        self.save_all_dirty()
        script = self.current_path.resolve()
        bps_json = json.dumps(self._serialized_breakpoints())

        if self.dbg_output and self.dbg_output.winfo_exists():
            self.dbg_output.config(state=tk.NORMAL)
            self.dbg_output.delete("1.0", tk.END)
            self.dbg_output.config(state=tk.DISABLED)

        cmd = [str(self.selected_python), "-u", "-c", DEBUGGER_RUNNER_CODE, str(script), bps_json]
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.repo_root),
                env=self._build_run_env(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                **_hidden_subprocess_kwargs(),
            )
        except OSError as exc:
            messagebox.showerror("Debugger Error", f"Failed to start debugger:\n{exc}")
            return

        self._dbg_proc = proc
        self._dbg_active = True
        self._dbg_paused = False
        self._sync_dbg_buttons()
        if self.right_notebook and self.dbg_tab:
            self.right_notebook.select(self.dbg_tab)
        if self.dbg_status_label:
            self.dbg_status_label.config(text=f"Debugger: Running {script.name}...")

        self._dbg_reader_thread = threading.Thread(target=self._dbg_read_loop, args=(proc,), daemon=True)
        self._dbg_reader_thread.start()

    def _send_dbg_cmd(self, payload: dict) -> None:
        proc = self._dbg_proc
        if not proc or proc.poll() is not None or not proc.stdin:
            return
        try:
            proc.stdin.write(json.dumps(payload) + "\n")
            proc.stdin.flush()
        except OSError:
            pass

    def dbg_continue(self) -> None:
        self._dbg_paused = False
        self._highlight_step_line(None)
        self._sync_dbg_buttons()
        self._send_dbg_cmd({"cmd": "continue"})

    def dbg_step_over(self) -> None:
        self._dbg_paused = False
        self._sync_dbg_buttons()
        self._send_dbg_cmd({"cmd": "step_over"})

    def dbg_step_into(self) -> None:
        self._dbg_paused = False
        self._sync_dbg_buttons()
        self._send_dbg_cmd({"cmd": "step_into"})

    def dbg_step_out(self) -> None:
        self._dbg_paused = False
        self._sync_dbg_buttons()
        self._send_dbg_cmd({"cmd": "step_out"})

    def dbg_eval_expr(self) -> None:
        if not self.dbg_eval_var or not (self._dbg_active and self._dbg_paused):
            return
        expr = self.dbg_eval_var.get().strip()
        if expr:
            self._send_dbg_cmd({"cmd": "eval", "expr": expr})

    def stop_debugger(self) -> None:
        self._send_dbg_cmd({"cmd": "stop"})
        proc = self._dbg_proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self._dbg_proc = None
        self._dbg_active = False
        self._dbg_paused = False
        self._dbg_current_file = None
        self._dbg_current_line = None
        self._highlight_step_line(None)
        self._sync_dbg_buttons()
        if self.dbg_status_label and self.dbg_status_label.winfo_exists():
            self.dbg_status_label.config(text="Debugger: Stopped")

    def _dbg_read_loop(self, proc: subprocess.Popen[str]) -> None:
        stdout = proc.stdout
        if not stdout:
            return
        for raw in iter(stdout.readline, ""):
            line = raw.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            self.root.after(0, lambda e=ev: self._handle_dbg_event(e))

        stderr_tail = ""
        if proc.stderr:
            try:
                stderr_tail = proc.stderr.read()
            except Exception:
                pass
        self.root.after(0, lambda err=stderr_tail: self._handle_dbg_exit(proc.returncode, err))

    def _handle_dbg_event(self, ev: dict) -> None:
        kind = ev.get("event")
        if kind == "output":
            prefix = "[DBG STDERR] " if ev.get("stream") == "stderr" else ""
            self._append_dbg_output(f"{prefix}{ev.get('text', '')}")
            return

        if kind == "eval_result":
            expr = ev.get("expr", "")
            if ev.get("ok"):
                self._append_dbg_output(f"[watch] {expr} = {ev.get('value')}\n")
            else:
                self._append_dbg_output(f"[watch ERROR] {expr}: {ev.get('error')}\n")
            return

        if kind in {"pause", "exception"}:
            self._dbg_paused = True
            self._sync_dbg_buttons()
            fpath = Path(ev.get("file", "")).resolve()
            lineno = int(ev.get("line", 1))
            self._dbg_current_file = fpath
            self._dbg_current_line = lineno

            if fpath.is_file() and fpath != self.current_path and fpath in self.open_tabs:
                self.switch_to_file(fpath)
            elif fpath.is_file() and fpath != self.current_path and self.repo_root and fpath.is_relative_to(self.repo_root.resolve()):
                self.open_file_in_tab(fpath)

            self._step_file = fpath
            self._step_line = lineno
            self._highlight_step_line(lineno)
            self._render_breakpoints_in_gutter()

            func_name = ev.get("func", "<module>")
            tag = "Paused (Exception)" if kind == "exception" else "Paused"
            if self.dbg_status_label:
                self.dbg_status_label.config(text=f"{tag}: {fpath.name}:{lineno} in {func_name}()")

            if kind == "exception" and ev.get("error"):
                self._append_dbg_output(f"\n{ev['error']}\n")

            self._populate_dbg_stack(ev.get("stack", []))
            self._populate_dbg_locals(ev.get("locals", []))
            self._sync_var_tree_from_locals(ev.get("locals", []))
            return

        if kind == "return":
            self._append_dbg_output(f"[return] {Path(ev.get('file', '')).name}:{ev.get('line')} -> {ev.get('value')}\n")
            return

        if kind == "exit":
            if ev.get("error"):
                self._append_dbg_output(f"\n{ev['error']}\n")

    def _handle_dbg_exit(self, code: int | None, stderr_tail: str) -> None:
        if stderr_tail.strip():
            self._append_dbg_output(f"\n[RUNNER STDERR]\n{stderr_tail.strip()}\n")
        self._dbg_active = False
        self._dbg_paused = False
        self._dbg_proc = None
        self._highlight_step_line(None)
        self._sync_dbg_buttons()
        if self.dbg_status_label and self.dbg_status_label.winfo_exists():
            self.dbg_status_label.config(text=f"Debugger: Exited (code {code})")
        self._append_dbg_output(f"\n[Process exited with code {code}]\n")

    def _populate_dbg_stack(self, stack: list[dict]) -> None:
        if not self.dbg_stack_tree:
            return
        self._dbg_stack_frames = list(reversed(stack))
        self.dbg_stack_tree.delete(*self.dbg_stack_tree.get_children())
        for i, frame in enumerate(self._dbg_stack_frames):
            fname = Path(frame.get("file", "")).name
            self.dbg_stack_tree.insert("", "end", iid=str(i), values=(frame.get("func", ""), fname, frame.get("line", "")))

    def _populate_dbg_locals(self, locals_list: list[dict]) -> None:
        if not self.dbg_locals_tree:
            return
        self.dbg_locals_tree.delete(*self.dbg_locals_tree.get_children())
        for item in locals_list:
            self.dbg_locals_tree.insert(
                "",
                "end",
                values=(item.get("name", ""), item.get("type", ""), item.get("size", ""), item.get("value", "")),
            )

    def _sync_var_tree_from_locals(self, locals_list: list[dict]) -> None:
        if not hasattr(self, "var_tree"):
            return
        self.var_tree.delete(*self.var_tree.get_children())
        for item in locals_list:
            self.var_tree.insert(
                "",
                "end",
                values=(item.get("name", ""), item.get("type", ""), item.get("size", ""), item.get("value", "")),
            )

    def _on_dbg_stack_select(self, _event=None) -> None:
        if not self.dbg_stack_tree:
            return
        sel = self.dbg_stack_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._dbg_stack_frames):
            frame = self._dbg_stack_frames[idx]
            fpath = Path(frame.get("file", "")).resolve()
            lineno = int(frame.get("line", 1))
            if fpath.is_file() and fpath != self.current_path and fpath in self.open_tabs:
                self.switch_to_file(fpath)
            self._highlight_step_line(lineno)