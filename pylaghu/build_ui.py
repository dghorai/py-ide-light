# -*- coding: utf-8 -*-
from __future__ import annotations

import time
import sys
import tkinter as tk
from tkinter import scrolledtext, ttk

from .bg_theme import ThemeMixin
from .gui_buttons import ActionsMixin
from .gui_session import SessionMixin
from .create_venv import CreateVirtualEnv
from .open_defn import OpenDefn
from .debugger import CodeDebugger
from .find_replace import FindReplaceController
from .consts import THEMES


class BuildUI(
    ThemeMixin, SessionMixin, ActionsMixin,
    CreateVirtualEnv, OpenDefn, CodeDebugger
):
    def _on_editor_copy(self, _event: tk.Event | None = None) -> None:
        self._suppress_autocomplete_until = time.monotonic() + 0.15
        self._close_autocomplete()

    def _on_editor_text_modified(self) -> None:
        self._sync_current_buffer()
        self._sync_line_numbers()
        self._schedule_syntax_highlighting(delay_ms=20)

    def open_find_bar(self) -> None:
        if hasattr(self, "_find_controller") and self._find_controller is not None:
            self._find_controller.open_find_bar()

    def open_replace_bar(self) -> None:
        if hasattr(self, "_find_controller") and self._find_controller is not None:
            self._find_controller.open_replace_bar()

    def close_find_bar(self) -> None:
        if hasattr(self, "_find_controller") and self._find_controller is not None:
            self._find_controller.close_bar()
    
    def _on_comment_shortcut(self, event: tk.Event) -> str | None:
        state = getattr(event, "state", 0)
        # Control (0x4) or Command/Meta (0x100000)
        if state & 0x4 or state & 0x100000:
            return self.toggle_comment_selection(event)
        return None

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

        self.create_venv_btn = self._make_flat_button(env_bar, "Create Venv", self.create_repo_venv)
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
        self.files_menu.add_separator()
        self.files_menu.add_command(
            label="Copy", command=lambda: self.copy_file_or_folder(self._context_target_item)
        )
        self.files_menu.add_command(
            label="Paste", command=lambda: self.paste_file_or_folder(self._context_target_dir)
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
        self.line_numbers.bind("<Button-1>", self.on_line_numbers_click)

        self.editor.grid(row=0, column=1, sticky="nsew")
        editor_vsb.grid(row=0, column=2, sticky="ns")
        editor_hsb.grid(row=1, column=1, sticky="ew")
        editor_body.rowconfigure(0, weight=1)
        editor_body.columnconfigure(1, weight=1)

        self._find_controller = FindReplaceController(
            editor=self.editor,
            theme=t,
            make_flat_entry=self._make_flat_entry,
            make_flat_button=self._make_flat_button,
            on_cursor_moved=self._on_cursor_moved,
            on_text_modified=self._on_editor_text_modified,
        )
        self._find_controller.build(parent=editor_container, anchor_before=editor_body)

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
        
        for seq in ("<Mod1-Key-slash>", "<Mod1-slash>", "<Alt-slash>"):
            try:
                self.editor.unbind(seq)
            except tk.TclError:
                pass

        self.editor.bind("<Control-slash>", self._on_comment_shortcut)
        self.editor.bind("<Control-question>", self._on_comment_shortcut)
        if sys.platform == "darwin":
            self.editor.bind("<Command-slash>", self._on_comment_shortcut)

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

        # Tab (iv): Debug
        self._build_debugger_tab(self.right_notebook)