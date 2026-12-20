# -*- coding: utf-8 -*-
from __future__ import annotations

import ast
import json
import os
import shlex
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from .consts import SESSION_RUNNER_CODE, _hidden_subprocess_kwargs


class SessionMixin:
    # --- Variable Explorer & Table Viewer ---
    def _send_session_msg(self, payload: dict, timeout: float = 15.0) -> dict:
        self._set_session_busy(True)
        try:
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
        finally:
            self._set_session_busy(False)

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

    # --- Session Process Lifecycle ---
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
        self._refresh_exec_status_signal()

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
        self._session_busy_count = getattr(self, "_session_busy_count", 0) + 1
        self._refresh_exec_status_signal()
        try:
            res = self._send_session_msg({"cmd": "exec", "code": code, "mode": mode}, timeout=timeout)
            self.refresh_session_vars()
            return res
        finally:
            self._session_busy_count = max(0, self._session_busy_count - 1)
            self._refresh_exec_status_signal()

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