# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from .consts import _hidden_subprocess_kwargs, venv_python_path


class CreateVirtualEnv:
    # --- User Define Virtual Environment ---
    def _resolve_venv_target(self, raw_input: str) -> Path:
        assert self.repo_root is not None
        cleaned = raw_input.strip()
        if not cleaned:
            return (self.repo_root / ".venv").resolve()
        candidate = Path(cleaned).expanduser()
        if candidate.is_absolute():
            return candidate.resolve()
        return (self.repo_root / candidate).resolve()

    def _prompt_new_venv_path(self) -> Path | None:
        assert self.repo_root is not None
        t = getattr(self, "theme", {})
        bg = t.get("surface_bg", "#1e1e1e")
        panel_bg = t.get("panel_bg", "#252526")
        fg = t.get("text_primary", "#ffffff")
        border = t.get("border_hairline", "#3c3c3c")

        dlg = tk.Toplevel(self.root)
        dlg.title("Create Virtual Environment")
        dlg.geometry("480x165")
        dlg.resizable(False, False)
        dlg.configure(bg=bg)
        dlg.transient(self.root)
        try:
            dlg.grab_set()
        except tk.TclError:
            pass

        tk.Label(
            dlg,
            text="Enter venv name or path (relative to project folder or full path):",
            anchor="w",
            bg=bg,
            fg=fg,
        ).pack(fill=tk.X, padx=12, pady=(12, 6))

        path_var = tk.StringVar(value=".venv")
        entry_row = tk.Frame(dlg, bg=bg)
        entry_row.pack(fill=tk.X, padx=12)

        entry = tk.Entry(
            entry_row,
            textvariable=path_var,
            bg=panel_bg,
            fg=fg,
            insertbackground=fg,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=border,
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 6))
        entry.select_range(0, tk.END)
        entry.focus_set()

        def browse_folder() -> None:
            current = path_var.get().strip()
            init_dir = str(self.repo_root.parent)
            if current:
                p = Path(current).expanduser()
                cand = p if p.is_absolute() else (self.repo_root / p)
                if cand.exists():
                    init_dir = str(cand if cand.is_dir() else cand.parent)
            chosen = filedialog.askdirectory(
                title="Choose Target Folder for New Virtual Environment",
                initialdir=init_dir,
                parent=dlg,
            )
            if chosen:
                chosen_path = Path(chosen).resolve()
                repo_resolved = self.repo_root.resolve()
                if chosen_path.is_relative_to(repo_resolved) and chosen_path != repo_resolved:
                    path_var.set(str(chosen_path.relative_to(repo_resolved)))
                else:
                    path_var.set(str(chosen_path))

        result: list[Path | None] = [None]

        def confirm(_event: tk.Event | None = None) -> None:
            result[0] = self._resolve_venv_target(path_var.get())
            dlg.destroy()

        def cancel(_event: tk.Event | None = None) -> None:
            dlg.destroy()

        if hasattr(self, "_make_flat_button"):
            self._make_flat_button(entry_row, "Browse...", browse_folder).pack(side=tk.RIGHT)
        else:
            tk.Button(entry_row, text="Browse...", command=browse_folder).pack(side=tk.RIGHT)

        btn_row = tk.Frame(dlg, bg=bg)
        btn_row.pack(fill=tk.X, padx=12, pady=(16, 12))

        if hasattr(self, "_make_flat_button"):
            self._make_flat_button(btn_row, "Cancel", cancel).pack(side=tk.RIGHT, padx=(6, 0))
            self._make_flat_button(btn_row, "Create", confirm, role="primary").pack(side=tk.RIGHT)
        else:
            tk.Button(btn_row, text="Cancel", command=cancel).pack(side=tk.RIGHT, padx=(6, 0))
            tk.Button(btn_row, text="Create", command=confirm).pack(side=tk.RIGHT)

        dlg.bind("<Return>", confirm)
        dlg.bind("<Escape>", cancel)
        try:
            self.root.wait_window(dlg)
        except tk.TclError:
            return None
        return result[0]

    def create_repo_venv(self) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return
        if self._creating_venv:
            return

        target_venv = self._prompt_new_venv_path()
        if target_venv is None:
            return

        if target_venv == self.repo_root.resolve():
            messagebox.showwarning(
                "Invalid Target",
                "Cannot create a virtual environment directly at the project root folder.",
            )
            return

        if target_venv.exists():
            if not target_venv.is_dir():
                messagebox.showerror("Path Conflict", f"A file already exists at:\n{target_venv}")
                return
            existing_py = venv_python_path(target_venv)
            if existing_py:
                messagebox.showinfo(
                    "Already Exists",
                    f"{target_venv} already looks like a virtual environment. Detecting interpreter...",
                )
                self._set_selected_python(existing_py, persist=True)
                return
            if any(target_venv.iterdir()):
                proceed = messagebox.askyesno(
                    "Folder Not Empty",
                    f"'{target_venv}' already exists and is not empty.\n"
                    "Create the virtual environment inside it anyway?",
                    icon=messagebox.WARNING,
                )
                if not proceed:
                    return

        try:
            target_venv.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Invalid Path", f"Cannot create parent folder:\n{exc}")
            return

        self._creating_venv = True
        self.create_venv_btn.config(state=tk.DISABLED)
        self.write_output(f"Creating virtual environment at {target_venv}...\n")

        def worker(venv_path: Path) -> None:
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "venv", str(venv_path)],
                    cwd=str(self.repo_root),
                    capture_output=True,
                    text=True,
                    **_hidden_subprocess_kwargs(),
                )
            except OSError as exc:
                err = str(exc)
                self.root.after(0, lambda p=venv_path, e=err: self._finish_create_venv(False, e, p))
                return

            detail = proc.stdout + (f"\n--- STDERR ---\n{proc.stderr}" if proc.stderr else "")
            self.root.after(
                0,
                lambda ok=(proc.returncode == 0), d=detail, p=venv_path: self._finish_create_venv(ok, d, p),
            )

        threading.Thread(target=worker, args=(target_venv,), daemon=True).start()

    def _finish_create_venv(self, ok: bool, detail: str, target_venv: Path) -> None:
        self._creating_venv = False
        self.create_venv_btn.config(state=tk.NORMAL)
        if ok:
            if self.repo_root:
                self._refresh_repo_tree(force_snapshot=True)
            py_exe = venv_python_path(target_venv)
            if py_exe:
                self._set_selected_python(py_exe, persist=True)
            else:
                self.detect_repo_venv(prefer_saved=False)
            self.write_output(f"Virtual environment ready at {target_venv}\n{detail}".strip())
        else:
            self.write_output(f"Failed to create virtual environment:\n{detail}")
