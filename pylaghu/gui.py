# -*- coding: utf-8 -*-
"""
Created on Sun Dec 13 10:19:48 2026

@author: Debabrata Ghorai, PhD

This lightweight Python IDE is designed for standalone projects, making it 
ideal when your primary IDEs are already tied to dedicated workspaces.

"""

from __future__ import annotations

import ast
from datetime import datetime
import importlib
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap
import time
import traceback
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from . import __version__
from .bg_theme import ThemeMixin
from .consts import (
    AUTO_CLOSE_CLOSERS,
    AUTO_CLOSE_PAIRS,
    BUILTIN_NAMES,
    CELL_MARKER_RE,
    DEDENT_EXIT_KEYWORDS,
    LOG_FILE,
    PYTHON_KEYWORDS,
    SKIP_DIRS,
    SKIP_EXTS,
    THEMES,
    load_saved_theme,
)
from .gui_buttons import ActionsMixin
from .gui_session import SessionMixin


def log_exception(exc_type: type[BaseException], exc_value: BaseException, exc_tb: object) -> None:
    formatted = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    timestamp = datetime.now().isoformat(timespec="seconds")
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"\n=== {timestamp} ===\n{formatted}")
    except OSError:
        pass


class PyLaghuIDE(ThemeMixin, SessionMixin, ActionsMixin):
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
        self._session_busy_count: int = 0
        self._exec_bar_saved_bg: str | None = None
        self._exec_status_saved_fg: str | None = None
        self._exec_status_wrap: tk.Frame | None = None
        self._exec_status_dot: tk.Canvas | None = None
        self._exec_status_label: tk.Label | None = None
        self._exec_dot_id: int | None = None

        # Stateful session + stepping state
        self._session_proc: subprocess.Popen[str] | None = None
        self._session_python: Path | None = None
        self._session_repo: Path | None = None
        self._step_line: int = 1
        self._step_file: Path | None = None

        # Autocomplete popup state (dot-autocomplete + identifier autocomplete)
        self._ac_popup: tk.Toplevel | None = None
        self._ac_listbox: tk.Listbox | None = None
        self._ac_items: list[dict] = []
        self._ac_mode: str = "dot"
        self._ac_replace_start: str = ""
        self._ac_target_expr: str = ""
        self._ac_import_module: str = ""
        self._ac_prefix: str = ""
        self._ac_start_index: str = ""
        self._ac_dot_index: str = ""
        self._context_target_dir: Path | None = None
        self._context_target_item: Path | None = None
        self._suppress_autocomplete_until: float = 0.0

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

    # Keep the rest of PyLaghuIDE's UI, editor, autocomplete, syntax highlighting,
    # tree/tab helpers, and _on_close() methods here from gui_v7.py.
    # (Omitted only the methods now living in ThemeMixin, SessionMixin, and ActionsMixin.)
    # _build_ui = None  # paste _build_ui and remaining methods from gui_v7.py
    
    def _on_editor_copy(self, _event: tk.Event | None = None) -> None:
        self._suppress_autocomplete_until = time.monotonic() + 0.15
        self._close_autocomplete()
    
    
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
        
        # Live Running / Idle execution signal
        status_wrap = tk.Frame(exec_bar, bg=t["exec_bg"])
        status_wrap.pack(side=tk.RIGHT, padx=(4, 10), pady=4)
        self._exec_status_wrap = status_wrap

        dot = tk.Canvas(status_wrap, width=12, height=12, bg=t["exec_bg"], highlightthickness=0, bd=0)
        self._exec_dot_id = dot.create_oval(2, 2, 10, 10, fill="#22c55e", outline="#22c55e", tags="exec_dot")
        dot.pack(side=tk.LEFT, padx=(0, 5), pady=2)
        self._exec_status_dot = dot

        self._exec_status_label = tk.Label(
            status_wrap, text="Idle", font=("Consolas", 8, "bold"), bg=t["exec_bg"], fg=t["text_muted"]
        )
        self._exec_status_label.pack(side=tk.LEFT)
        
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
        self.editor.bind("<Double-1>", self._on_editor_double_click)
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
        self.editor.bind("<Control-c>", self._on_editor_copy, add="+")
        self.editor.bind("<Control-C>", self._on_editor_copy, add="+")
        self.editor.bind("<<Copy>>", self._on_editor_copy, add="+")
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
        self.editor.bind("<Control-Button-1>", self._on_editor_ctrl_click)
        self.editor.bind("<Command-Button-1>", self._on_editor_ctrl_click)
    
    def _symbol_at_index(self, tk_index: str) -> str:
        line_no = int(tk_index.split(".")[0])
        col_no = int(tk_index.split(".")[1])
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
    
    def _resolve_module_file(self, module_name: str) -> Path | None:
        if not self.repo_root or not module_name:
            return None
        parts = module_name.split(".")
        candidate_file = (self.repo_root / Path(*parts)).with_suffix(".py")
        if candidate_file.is_file():
            return candidate_file.resolve()
        candidate_pkg = self.repo_root / Path(*parts) / "__init__.py"
        if candidate_pkg.is_file():
            return candidate_pkg.resolve()
        return None
    
    def _extract_def_snippet(self, source: str, symbol: str) -> tuple[str, str, int] | None:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return None
    
        lines = source.splitlines()
        parts = symbol.split(".")
        target_name = parts[-1]
    
        def _snippet_for(node: ast.AST) -> tuple[str, int] | None:
            start = getattr(node, "lineno", None)
            end = getattr(node, "end_lineno", None)
            if not start or not end:
                return None
            if getattr(node, "decorator_list", None):
                dec_starts = [d.lineno for d in node.decorator_list if getattr(d, "lineno", None)]
                if dec_starts:
                    start = min(start, *dec_starts)
            block = "\n".join(lines[start - 1 : end])
            return textwrap.dedent(block), start
    
        if len(parts) > 1:
            parent_name = parts[-2]
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == parent_name:
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and item.name == target_name:
                            snip = _snippet_for(item)
                            if snip:
                                kind = "class" if isinstance(item, ast.ClassDef) else "def"
                                return f"{kind} {symbol}", snip[0], snip[1]
    
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == target_name:
                snip = _snippet_for(node)
                if snip:
                    kind = "class" if isinstance(node, ast.ClassDef) else "def"
                    return f"{kind} {target_name}", snip[0], snip[1]
    
        return None
        
    def _find_symbol_in_repo(self, symbol: str) -> tuple[Path, str, int] | None:
        if not self.repo_root:
            return None
        target = symbol.split(".")[-1]
        for root_dir, dirs, files in os.walk(self.repo_root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = Path(root_dir) / fname
                try:
                    src = fpath.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                found = self._extract_def_snippet(src, target)
                if found:
                    _kind, snippet, line_no = found
                    return fpath.resolve(), snippet, line_no
                # Fallback if AST parse fails (e.g., stray indentation in file)
                lines = src.splitlines()
                for idx, line in enumerate(lines, start=1):
                    stripped = line.lstrip()
                    if stripped.startswith((f"def {target}(", f"async def {target}(")):
                        snippet = "\n".join(lines[idx - 1 : min(len(lines), idx + 40)])
                        return fpath.resolve(), snippet, idx
        return None
    
    def _open_definition_in_editable_tab(self, symbol: str) -> bool:
        source = self.editor.get("1.0", "end-1c")
        src_label = self.current_path.name if self.current_path else "buffer.py"

        found = self._extract_def_snippet(source, symbol)
        resolved_source = src_label

        if found is None:
            imports = self._extract_imports_from_source(source)
            root_sym = symbol.split(".")[0]
            if root_sym in imports:
                mod_path = imports[root_sym]
                candidates = [
                    self._resolve_module_file(mod_path),
                    self._resolve_module_file(mod_path.rsplit(".", 1)[0]) if "." in mod_path else None,
                ]
                target = symbol.split(".", 1)[1] if "." in symbol else mod_path.rsplit(".", 1)[-1]
                for mod_file in candidates:
                    if mod_file is None:
                        continue
                    if mod_file in self.open_tabs:
                        mod_source = self.open_tabs[mod_file]["content"]
                    else:
                        try:
                            mod_source = mod_file.read_text(encoding="utf-8")
                        except (OSError, UnicodeDecodeError):
                            continue
                    found = self._extract_def_snippet(mod_source, target)
                    if found is not None:
                        resolved_source = mod_file.name
                        break

        if found is None:
            repo_hit = self._find_symbol_in_repo(symbol)
            if repo_hit is not None:
                mod_file, snippet, start_line = repo_hit
                found = (f"def {symbol.split('.')[-1]}", snippet, start_line)
                resolved_source = mod_file.name

        if found is None:
            return False

        _kind_label, snippet, start_line = found
        base_key = self.current_path or Path("buffer.py")
        tab_key = Path(f"{base_key}::def::{symbol}")

        if tab_key not in self.open_tabs:
            header = f"# Extracted from {resolved_source} (line {start_line}) — editable tab\n\n"
            self.open_tabs[tab_key] = {
                "content": header + snippet + "\n",
                "dirty": False,
                "virtual": True,
                "label": f"{symbol} ({resolved_source})",
                "source_path": mod_file,
                "symbol": symbol.split(".")[-1],
                "start_line": start_line,
            }

        self.switch_to_file(tab_key)
        self.editor.focus_set()
        return True
    
    def _on_editor_ctrl_click(self, event: tk.Event) -> str | None:
        if not (event.state & 0x4) and not (event.state & 0x100000):
            return None
        self._close_autocomplete()
        idx = self.editor.index(f"@{event.x},{event.y}")
        sym = self._symbol_at_index(idx)
        if not sym:
            return None
        if self._open_definition_in_editable_tab(sym):
            return "break"
        self.append_output(f"[Go to definition] Could not find source for '{sym}'")
        return None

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
        stripped_lstrip = before_cursor.strip()

        if stripped_before.endswith((":", "(", "[", "{")):
            inner_indent = indent + "    "
            if next_char in {")", "]", "}"}:
                self.editor.insert(tk.INSERT, f"\n{inner_indent}\n{indent}")
                self.editor.mark_set(tk.INSERT, f"{line_no + 1}.{len(inner_indent)}")
            else:
                self.editor.insert(tk.INSERT, "\n" + inner_indent)
        elif indent and any(
            stripped_lstrip == kw or stripped_lstrip.startswith(kw + " ")
            for kw in DEDENT_EXIT_KEYWORDS
        ):
            # Normalize tab/space width to 4-space step for clean dedent out of blocks
            expanded = indent.expandtabs(4)
            dedented = expanded[:-4] if len(expanded) >= 4 else ""
            self.editor.insert(tk.INSERT, "\n" + dedented)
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
            if state.get("virtual"):
                continue  # (or preserve in _remap_open_tabs)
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

    
    def _collect_project_folders(self) -> list[Path]:
        if not self.repo_root:
            return []
        folders: list[Path] = [self.repo_root.resolve()]
        for root_dir, dirs, _files in os.walk(self.repo_root):
            dirs[:] = sorted([d for d in dirs if d not in SKIP_DIRS])
            for d in dirs:
                folders.append((Path(root_dir) / d).resolve())
        return folders

    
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

    def _collect_expanded_tree_paths(self, parent_id: str = "") -> set[Path]:
        expanded: set[Path] = set()
        for child in self.tree.get_children(parent_id):
            vals = self.tree.item(child, "values")
            if self.tree.item(child, "open") and vals:
                expanded.add(Path(vals[0]).resolve())
            expanded.update(self._collect_expanded_tree_paths(child))
        return expanded

    def _refresh_repo_tree(
        self,
        force_snapshot: bool = False,
        expand_paths: set[Path] | None = None,
    ) -> None:
        if not self.repo_root or not self.repo_root.is_dir():
            return
        expanded_paths = self._collect_expanded_tree_paths("")
        if expand_paths:
            repo_resolved = self.repo_root.resolve()
            for p in expand_paths:
                cur = p.resolve()
                while True:
                    expanded_paths.add(cur)
                    if cur == repo_resolved or cur.parent == cur:
                        break
                    cur = cur.parent

        selected_paths = {
            str(Path(self.tree.item(item, "values")[0]).resolve())
            for item in self.tree.selection()
            if self.tree.item(item, "values")
        }
        self._populate_tree("", self.repo_root, expanded_paths=expanded_paths)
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
            if state.get("virtual"):
                continue  # (or preserve in _remap_open_tabs)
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
        for tab_path, state in list(self.open_tabs.items()):
            if state.get("virtual"):
                continue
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

    # --- Autocomplete: Dot-Autocomplete + Previously Written Identifier Autocomplete ---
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
    
    def _resolve_dot_candidates(self, chain: str, import_hint: str, source: str) -> list[str]:
        target = import_hint or chain
        candidates: set[str] = set()

        # 1. Try importing module/submodule chain (e.g. "os" or "os.path")
        parts = target.split(".")
        obj = None
        for i in range(len(parts), 0, -1):
            mod_name = ".".join(parts[:i])
            try:
                obj = importlib.import_module(mod_name)
                for attr in parts[i:]:
                    obj = getattr(obj, attr)
                break
            except Exception:
                obj = None

        if obj is not None:
            candidates.update(name for name in dir(obj) if not name.startswith("__"))

        # 2. Fallback: attributes seen in the current buffer for this chain/root
        root_name = chain.split(".")[0]
        candidates.update(
            re.findall(rf"\b{re.escape(chain)}\.([A-Za-z_][A-Za-z0-9_]*)", source)
        )
        if not candidates:
            candidates.update(
                re.findall(rf"\b{re.escape(root_name)}\.([A-Za-z_][A-Za-z0-9_]*)", source)
            )

        return sorted(candidates)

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
        elif re.search(rf"^\s*import\s+.*\b{re.escape(root_name)}\b", source, re.M):
            import_hint = chain

        dot_col = col_no - len(prefix) - 1
        dot_index = f"{line_no}.{max(dot_col, 0)}"
        return chain, import_hint, prefix, dot_index
    
    def _get_identifier_context(self) -> tuple[str, str] | None:
        line_no = self._get_cursor_line()
        col_no = int(self.editor.index(tk.INSERT).split(".")[1])
        line_text = self.editor.get(f"{line_no}.0", f"{line_no}.{col_no}")
        if not line_text or re.search(r"[A-Za-z_]\w*\.[A-Za-z_]\w*$", line_text):
            return None
        m = re.search(r"([A-Za-z_]\w*)$", line_text)
        if not m:
            return None
        prefix = m.group(1)
        if len(prefix) < 1:  # change to 2 if you want less noise
            return None
        return prefix, f"{line_no}.{col_no - len(prefix)}"
    
    def _collect_script_symbols(self, prefix: str) -> list[dict]:
        source = self.editor.get("1.0", "end-1c")
        symbols: dict[str, dict] = {}

        def add(name: str, kind: str, suffix: str = "") -> None:
            if not name or not name.isidentifier() or name == prefix:
                return
            if prefix and not name.startswith(prefix):
                return
            symbols.setdefault(name, {"name": name, "kind": kind, "suffix": suffix})

        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add(node.name, "func", "()")
                    for a in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                        add(a.arg, "var")
                elif isinstance(node, ast.ClassDef):
                    add(node.name, "class", "()")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        add(alias.asname or alias.name.split(".")[0], "module")
                elif isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        if alias.name != "*":
                            add(alias.asname or alias.name, "module")
                elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    add(node.id, "var")
        except SyntaxError:
            for name in re.findall(r"\b([A-Za-z_]\w*)\b", source):
                add(name, "var")

        for kw in PYTHON_KEYWORDS:
            add(kw, "keyword")

        priority = {"var": 0, "func": 1, "class": 2, "module": 3, "keyword": 4}
        return sorted(
            symbols.values(),
            key=lambda x: (priority.get(x["kind"], 9), x["name"].lower()),
        )[:60]

    def _close_autocomplete(self) -> None:
        if self._ac_popup is not None:
            try:
                self._ac_popup.destroy()
            except Exception:
                pass
        self._ac_popup = None
        self._ac_listbox = None
        self._ac_items = []
        self._ac_mode = "dot"
        self._ac_target_expr = ""
        self._ac_import_module = ""
        self._ac_prefix = ""
        self._ac_start_index = ""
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

    def _open_autocomplete_popup(self, items: list[dict], anchor_index: str) -> None:
        t = self.theme
        self._ac_items = items
        bbox = self.editor.bbox(anchor_index) or self.editor.bbox(tk.INSERT)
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
            self._ac_listbox.insert(tk.END, f"{item['name']}{item.get('suffix', '')}")
        self._ac_listbox.selection_set(0)
        self._ac_listbox.activate(0)
        self._ac_popup.geometry(f"+{x_abs}+{y_abs}")
    
    def _local_dot_completions(
        self,
        target_expr: str,
        import_hint: str,
        prefix: str,
    ) -> list[dict]:
        source = self.editor.get("1.0", "end-1c")
        root = target_expr.split(".")[0]
        mod_target = import_hint or target_expr

        if not import_hint and re.search(rf"^\s*import\s+.*\b{re.escape(root)}\b", source, re.M):
            mod_target = target_expr

        parts = mod_target.split(".")
        obj = None
        for i in range(len(parts), 0, -1):
            try:
                obj = importlib.import_module(".".join(parts[:i]))
                for attr in parts[i:]:
                    obj = getattr(obj, attr)
                break
            except Exception:
                obj = None

        include_private = prefix.startswith("_")
        entries: dict[str, dict] = {}

        def add(name: str, kind: str = "attr", suffix: str = "") -> None:
            if not name or not name.isidentifier():
                return
            if not include_private and name.startswith("_"):
                return
            if prefix and not name.startswith(prefix):
                return
            entries.setdefault(name, {"name": name, "kind": kind, "suffix": suffix})

        if obj is not None:
            for attr in dir(obj):
                if not include_private and attr.startswith("_"):
                    continue
                kind, suffix = "attr", ""
                try:
                    val = getattr(obj, attr)
                    if callable(val):
                        kind, suffix = "func", "()"
                except Exception:
                    pass
                add(attr, kind=kind, suffix=suffix)

        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name in {root, parts[-1]}:
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            add(item.name, kind="func", suffix="()")
        except SyntaxError:
            pass

        for attr in re.findall(rf"\b{re.escape(target_expr)}\.([A-Za-z_]\w*)", source):
            add(attr, kind="attr", suffix="")

        priority = {"func": 0, "class": 1, "module": 2, "attr": 3}
        return sorted(
            entries.values(),
            key=lambda x: (priority.get(x["kind"], 9), x["name"].lower()),
        )[:80]
    
    
    def _show_autocomplete_for_dot(self) -> None:
        ctx = self._get_dot_context()
        if ctx is None:
            self._close_autocomplete()
            return
        target_expr, import_hint, prefix, dot_index = ctx
        items: list[dict] = []
        if self.repo_root and self.selected_python.is_file():
            res = self._send_session_msg(
                {
                    "cmd": "complete",
                    "target": target_expr,
                    "import_module": import_hint,
                    "prefix": prefix,
                    "include_private": prefix.startswith("_"),
                },
                timeout=2.0,
            )
            if res.get("ok") and isinstance(res.get("items"), list):
                items = [x for x in res["items"] if isinstance(x, dict) and "name" in x]
        if not items:
            items = self._local_dot_completions(target_expr, import_hint, prefix)
        if not items:
            self._close_autocomplete()
            return

        self._ac_mode = "dot"
        self._ac_dot_index = dot_index
        self._ac_replace_start = self.editor.index(f"{dot_index}+1c")
        self._open_autocomplete_popup(items, self._ac_replace_start)
        

    def _show_autocomplete_for_identifier(self) -> None:
        ctx = self._get_identifier_context()
        if ctx is None:
            self._close_autocomplete()
            return
        prefix, start_index = ctx
        items = self._collect_script_symbols(prefix)
        if not items:
            self._close_autocomplete()
            return
        self._ac_mode = "ident"
        self._ac_replace_start = self.editor.index(start_index)
        self._open_autocomplete_popup(items, self._ac_replace_start)

    def _accept_autocomplete(self) -> str:
        if self._ac_listbox is None or not self._ac_items or not self._ac_replace_start:
            self._close_autocomplete()
            return "break"
        sel = self._ac_listbox.curselection()
        idx = sel[0] if sel else 0
        chosen_name = str(self._ac_items[idx].get("name", ""))
        if not chosen_name:
            self._close_autocomplete()
            return "break"
        start = self._ac_replace_start
        cursor_now = self.editor.index(tk.INSERT)
        if self.editor.compare(cursor_now, ">=", start):
            self.editor.delete(start, cursor_now)
        self.editor.insert(start, chosen_name)
        self.editor.mark_set(tk.INSERT, f"{start}+{len(chosen_name)}c")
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
        if event.state & 0x4 or event.state & 0x100000:
            return
        if event.char == ".":
            self._show_autocomplete_for_dot()
            return
        if self._ac_popup is not None and self._ac_popup.winfo_exists():
            if event.keysym in {
                "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                "Up", "Down", "Return", "KP_Enter", "Tab", "Escape",
            }:
                return
            if event.keysym in {"space", "parenleft", "parenright", "bracketleft", "bracketright", "comma", "colon", "equal"}:
                self._close_autocomplete()
                return
            if self._ac_mode == "dot":
                self._show_autocomplete_for_dot()
            else:
                self._show_autocomplete_for_identifier()
            return
        if event.char and (event.char.isalnum() or event.char == "_"):
            self._show_autocomplete_for_identifier()

    def _on_editor_click(self, _event=None) -> None:
        self._close_autocomplete()
        self._on_cursor_moved()

    def _on_editor_double_click(self, event: tk.Event) -> str:
        """Select strictly the identifier, number, or inner string under the cursor."""
        self._close_autocomplete()
        idx = self.editor.index(f"@{event.x},{event.y}")
        line_no, col_str = idx.split(".")
        col = int(col_str)
        line_text = self.editor.get(f"{line_no}.0", f"{line_no}.end")
        if not line_text:
            return "break"

        # 1. Identifier / keyword / function / variable name
        if col < len(line_text) and (line_text[col].isalnum() or line_text[col] == "_"):
            left = col
            while left > 0 and (line_text[left - 1].isalnum() or line_text[left - 1] == "_"):
                left -= 1
            right = col
            while right < len(line_text) and (line_text[right].isalnum() or line_text[right] == "_"):
                right += 1
        # 2. Inner string content if double-clicking inside quotes
        elif col < len(line_text) and line_text[col] not in {'"', "'"}:
            left_q = max(line_text.rfind('"', 0, col), line_text.rfind("'", 0, col))
            if left_q != -1:
                quote = line_text[left_q]
                right_q = line_text.find(quote, col)
                if right_q != -1:
                    left, right = left_q + 1, right_q
                else:
                    left, right = col, min(col + 1, len(line_text))
            else:
                left, right = col, min(col + 1, len(line_text))
        else:
            left, right = col, min(col + 1, len(line_text))

        self.editor.tag_remove("sel", "1.0", tk.END)
        self.editor.tag_add("sel", f"{line_no}.{left}", f"{line_no}.{right}")
        self.editor.mark_set(tk.INSERT, f"{line_no}.{right}")
        self._on_cursor_moved()
        return "break"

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
            tab_label = str(state.get("label") or path.name)
            tab_frame = tk.Frame(self.tab_bar, bg=t["subtle_bg"])
            tab_frame.pack(side=tk.LEFT, padx=(0, 2), pady=2)

            is_active = path == self.current_path
            star = " *" if state.get("dirty") else ""
            btn = tk.Button(
                tab_frame,
                text=f"{tab_label}{star}",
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
        state = self.open_tabs[path]
        self._close_autocomplete()
        if path == self.current_path:
            self._sync_current_buffer()

        if state.get("dirty") and not state.get("virtual"):
            choice = messagebox.askyesnocancel(
                "Unsaved Changes",
                f"Save changes to {path.name} before closing?",
            )
            if choice is None:
                return
            if choice and not state.get("virtual"):
                self._write_path(path, state["content"])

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

    def _populate_tree(self, parent_id: str, folder: Path, expanded_paths: set[Path] | None = None) -> None:
        self.tree.delete(*self.tree.get_children(parent_id))
        try:
            entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return

        for entry in entries:
            if entry.name in SKIP_DIRS:
                continue
            resolved = entry.resolve()
            is_open = bool(expanded_paths and resolved in expanded_paths)
            node_id = self.tree.insert(parent_id, "end", text=entry.name, values=[str(entry)], open=is_open)
            if entry.is_dir():
                self._populate_tree(node_id, entry, expanded_paths=expanded_paths)
                
    def _on_tree_double_click(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        if values:
            target = Path(values[0])
            if target.is_file():
                self.open_file_in_tab(target)
    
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

    def _reload_clean_open_tabs(self) -> None:
        self._sync_current_buffer()
        for path, state in list(self.open_tabs.items()):
            if state.get("virtual"):
                continue  # (or preserve in _remap_open_tabs)
                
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

    def _on_close(self) -> None:
        if self._auto_refresh_after_id is not None:
            try:
                self.root.after_cancel(self._auto_refresh_after_id)
            except Exception:
                pass
        self._close_autocomplete()
        self._sync_current_buffer()
        dirty_files = [
            p for p, s in self.open_tabs.items()
            if s["dirty"] and not s.get("virtual")
        ]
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