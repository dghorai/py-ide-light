# -*- coding: utf-8 -*-
from __future__ import annotations

import ast
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from .consts import (
    CANDIDATE_VENV_NAMES,
    _hidden_subprocess_kwargs,
    load_saved_venvs,
    save_venv_for_repo,
    venv_python_path,
)


class ActionsMixin:
    # --- Interpreter & Venv Actions ---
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
            
    # --- Project, File & Folder Actions ---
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
        self._refresh_repo_tree(force_snapshot=True, expand_paths={dest_path.parent, dest_path})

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
        self._refresh_repo_tree(force_snapshot=True, expand_paths={dest_folder, dest_path})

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
        self._refresh_repo_tree(force_snapshot=True, expand_paths={target_resolved.parent})
    
    def copy_file_or_folder(self, target_override: Path | None = None) -> None:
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
            messagebox.showwarning("Cannot Copy Root", "You cannot copy the open project root folder.")
            return
        if not target_resolved.exists():
            return

        self._clipboard_path = target_resolved

    def _unique_copy_destination(self, dest_folder: Path, source_path: Path) -> Path:
        candidate = (dest_folder / source_path.name).resolve()
        if not candidate.exists():
            return candidate

        stem = source_path.stem if source_path.is_file() else source_path.name
        suffix = source_path.suffix if source_path.is_file() else ""
        idx = 1
        while True:
            name = f"{stem}_copy{'' if idx == 1 else f'_{idx}'}{suffix}"
            candidate = (dest_folder / name).resolve()
            if not candidate.exists():
                return candidate
            idx += 1

    def paste_file_or_folder(self, dest_dir_override: Path | None = None) -> None:
        if not self.repo_root:
            messagebox.showwarning("No Folder Open", "Open a project folder first.")
            return

        src = self._clipboard_path
        if not src or not src.exists():
            messagebox.showinfo("Clipboard Empty", "Copy a file or folder first.")
            return

        repo_resolved = self.repo_root.resolve()
        dest_dir = (dest_dir_override or repo_resolved).resolve()
        if dest_dir.is_file():
            dest_dir = dest_dir.parent

        try:
            dest_dir.relative_to(repo_resolved)
        except ValueError:
            messagebox.showwarning("Outside Project", "Can only paste inside the open project folder.")
            return

        src_resolved = src.resolve()
        if src_resolved.is_dir() and (dest_dir == src_resolved or dest_dir.is_relative_to(src_resolved)):
            messagebox.showwarning("Invalid Paste", "Cannot paste a folder into itself or its subfolder.")
            return

        dest_path = self._unique_copy_destination(dest_dir, src_resolved)
        try:
            if src_resolved.is_dir():
                shutil.copytree(src_resolved, dest_path)
            else:
                shutil.copy2(src_resolved, dest_path)
        except OSError as exc:
            messagebox.showerror("Paste Error", f"Could not paste '{src_resolved.name}':\n{exc}")
            return

        self._refresh_repo_tree(force_snapshot=True, expand_paths={dest_dir, dest_path})
        if dest_path.is_file():
            self.open_file_in_tab(dest_path)
            self.editor.focus_set()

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

        self._refresh_repo_tree(force_snapshot=True, expand_paths={target_folder.parent, target_folder})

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

        self._refresh_repo_tree(force_snapshot=True, expand_paths={target_file.parent})
        self.open_file_in_tab(target_file)
        self.editor.focus_set()

    def _write_path(self, path: Path, content: str) -> bool:
        state = self.open_tabs.get(path, {})
        if state.get("virtual"):
            source_path: Path | None = state.get("source_path")
            symbol_name: str | None = state.get("symbol")
            if not source_path or not source_path.is_file() or not symbol_name:
                messagebox.showwarning("Save Skipped", "Cannot determine original source file for this tab.")
                return False

            lines_in = content.splitlines()
            if lines_in and lines_in[0].startswith("# Extracted from "):
                lines_in = lines_in[1:]
                while lines_in and not lines_in[0].strip():
                    lines_in.pop(0)
            edited_block = "\n".join(lines_in).rstrip() + "\n"

            try:
                original_src = source_path.read_text(encoding="utf-8")
                tree = ast.parse(original_src)
            except (OSError, UnicodeDecodeError, SyntaxError) as exc:
                messagebox.showerror("Save Error", f"Could not update {source_path.name}:\n{exc}")
                return False

            target_node = None
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if node.name == symbol_name:
                        target_node = node
                        break

            if target_node is None or not getattr(target_node, "end_lineno", None):
                messagebox.showwarning(
                    "Save Skipped",
                    f"Could not locate '{symbol_name}' in {source_path.name} to update.",
                )
                return False

            src_lines = original_src.splitlines(keepends=True)
            start_idx = target_node.lineno - 1
            end_idx = target_node.end_lineno
            new_src = "".join(src_lines[:start_idx]) + edited_block + "".join(src_lines[end_idx:])

            try:
                source_path.write_text(new_src, encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Save Error", f"Could not save {source_path.name}:\n{exc}")
                return False

            state["dirty"] = False
            if source_path in self.open_tabs:
                self.open_tabs[source_path]["content"] = new_src
                if source_path == self.current_path:
                    self.editor.delete("1.0", tk.END)
                    self.editor.insert("1.0", new_src)
                    self.editor.edit_modified(False)
                    self._apply_syntax_highlighting()
            self._repo_snapshot = self._build_repo_snapshot()
            return True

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

    # --- Execution Actions ---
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
        self._refresh_exec_status_signal()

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
        self._refresh_exec_status_signal()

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
        self._refresh_exec_status_signal()
