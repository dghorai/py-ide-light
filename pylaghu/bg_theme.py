# -*- coding: utf-8 -*-
from __future__ import annotations

import tkinter as tk
from tkinter import ttk  # scrolledtext

from .consts import THEMES, save_theme_choice


class ThemeMixin:
    def _is_code_running(self) -> bool:
        return bool(self._run_file_busy or self._session_busy_count > 0)

    def _set_exec_running_state(self, running: bool, label: str | None = None) -> None:
        if not hasattr(self, "step_status_label") or not self.step_status_label.winfo_exists():
            return
        t = self.theme
        if running:
            is_dark = "Dark" in self.current_theme_name or "Mocha" in self.current_theme_name
            pill_bg = "#14532d" if is_dark else "#dcfce7"
            pill_fg = "#bbf7d0" if is_dark else "#166534"
            self.step_status_label.configure(bg=pill_bg, fg=pill_fg, padx=8, pady=2)
            if label:
                self.step_status_label.config(text=label)
        else:
            self.step_status_label.configure(bg=t["exec_bg"], fg=t["text_primary"], padx=0, pady=0)
            self._update_cursor_status()

    def _refresh_exec_status_signal(self) -> None:
        running = bool(getattr(self, "_run_file_busy", False)) or getattr(self, "_session_busy_count", 0) > 0
        t = self.theme
        is_dark = "Dark" in self.current_theme_name or "Mocha" in self.current_theme_name

        dot_color = ("#ef4444" if is_dark else "#dc2626") if running else ("#22c55e" if is_dark else "#16a34a")
        label_color = ("#fca5a5" if is_dark else "#dc2626") if running else ("#86efac" if is_dark else "#16a34a")
        label_text = "Running" if running else "Idle"

        wrap = getattr(self, "_exec_status_wrap", None)
        if (wrap is None or not wrap.winfo_exists()) and getattr(self, "exec_bar", None) is not None and self.exec_bar.winfo_exists():
            wrap = next((w for w in self.exec_bar.winfo_children() if isinstance(w, tk.Frame)), None)
            self._exec_status_wrap = wrap

        if wrap is not None and wrap.winfo_exists():
            wrap.configure(bg=t["exec_bg"])
            children = wrap.winfo_children()
            dot = getattr(self, "_exec_status_dot", None)
            if dot is None or not dot.winfo_exists():
                dot = next((c for c in children if isinstance(c, tk.Canvas)), None)
                self._exec_status_dot = dot
            label = getattr(self, "_exec_status_label", None)
            if label is None or not label.winfo_exists():
                label = next((c for c in children if isinstance(c, tk.Label)), None)
                self._exec_status_label = label
        else:
            dot = getattr(self, "_exec_status_dot", None)
            label = getattr(self, "_exec_status_label", None)

        if dot is not None and dot.winfo_exists():
            dot.configure(bg=t["exec_bg"])
            dot_id = getattr(self, "_exec_dot_id", None)
            if dot_id is not None:
                dot.itemconfigure(dot_id, fill=dot_color, outline=dot_color)
            else:
                dot.itemconfigure("exec_dot", fill=dot_color, outline=dot_color)
            dot.update_idletasks()

        if label is not None and label.winfo_exists():
            label.configure(text=label_text, bg=t["exec_bg"], fg=label_color)

    def _set_session_busy(self, busy: bool) -> None:
        self._session_busy_count = self._session_busy_count + 1 if busy else max(0, self._session_busy_count - 1)
        self._refresh_exec_status_signal()

    def _set_exec_status(self, running: bool, text: str | None = None) -> None:
        is_dark = "Dark" in self.current_theme_name or "Mocha" in self.current_theme_name
        color = ("#f87171" if is_dark else "#dc2626") if running else ("#4ade80" if is_dark else "#16a34a")

        if hasattr(self, "_exec_dot_canvas") and self._exec_dot_canvas.winfo_exists():
            if hasattr(self, "_exec_dot_id"):
                self._exec_dot_canvas.itemconfigure(self._exec_dot_id, fill=color, outline=color)
        elif hasattr(self, "_exec_dot_label") and self._exec_dot_label.winfo_exists():
            self._exec_dot_label.configure(fg=color)

        if hasattr(self, "_exec_status_label") and self._exec_status_label.winfo_exists():
            self._exec_status_label.configure(
                text=text or ("Running" if running else "Idle"),
                fg=color,
            )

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
            if hasattr(self, "_refresh_exec_status_signal"):
                self._refresh_exec_status_signal()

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
            self._render_breakpoints_in_gutter()  # for debug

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