# -*- coding: utf-8 -*-
from __future__ import annotations

import re
import tkinter as tk
from typing import Callable, Optional


class FindReplaceController:
    """In-editor Find bar and Find+Replace bar controller for a Tkinter Text widget."""

    def __init__(
        self,
        editor: tk.Text,
        theme: dict,
        make_flat_entry: Callable[..., tk.Entry],
        make_flat_button: Callable[..., tk.Widget],
        on_cursor_moved: Callable[[], None],
        on_text_modified: Callable[[], None],
    ) -> None:
        self.editor = editor
        self.theme = theme
        self._make_flat_entry = make_flat_entry
        self._make_flat_button = make_flat_button
        self._on_cursor_moved = on_cursor_moved
        self._on_text_modified = on_text_modified

        self._find_var = tk.StringVar()
        self._replace_var = tk.StringVar()
        self._find_matches: list[tuple[str, str]] = []
        self._find_idx = -1
        self._replace_visible = False

        self._find_bar: Optional[tk.Frame] = None
        self._find_row: Optional[tk.Frame] = None
        self._replace_row: Optional[tk.Frame] = None
        self._find_entry: Optional[tk.Entry] = None
        self._replace_entry: Optional[tk.Entry] = None
        self._find_count_label: Optional[tk.Label] = None
        self._anchor_widget: Optional[tk.Misc] = None
        
        self._match_word_var = tk.BooleanVar(value=True)
        self._case_sensitive_var = tk.BooleanVar(value=False)

        self._find_var.trace_add("write", lambda *_args: self._update_find_matches(select_first=True))

    def build(self, parent: tk.Frame, anchor_before: tk.Misc) -> tk.Frame:
        t = self.theme
        self._anchor_widget = anchor_before

        bar = tk.Frame(parent, bg=t["subtle_bg"], relief=tk.FLAT, bd=0, highlightthickness=0)

        row1 = tk.Frame(bar, bg=t["subtle_bg"])
        row1.pack(fill=tk.X, padx=6, pady=(4, 4))
        tk.Checkbutton(
            row1, text="Word", variable=self._match_word_var,
            command=lambda: self._update_find_matches(select_first=False),
            bg=t["subtle_bg"], fg=t["text_primary"], selectcolor=t["panel_bg"],
            activebackground=t["subtle_bg"], bd=0, highlightthickness=0,
        ).pack(side=tk.LEFT, padx=(6, 2))
        
        tk.Checkbutton(
            row1, text="Case", variable=self._case_sensitive_var,
            command=lambda: self._update_find_matches(select_first=False),
            bg=t["subtle_bg"], fg=t["text_primary"], selectcolor=t["panel_bg"],
            activebackground=t["subtle_bg"], bd=0, highlightthickness=0,
        ).pack(side=tk.LEFT, padx=2)
        lbl = tk.Label(row1, text="Find:", font=("Segoe UI", 9, "bold"), bg=t["subtle_bg"], fg=t["text_primary"])
        lbl.pack(side=tk.LEFT, padx=(2, 4))

        entry = self._make_flat_entry(row1, self._find_var, font=("Consolas", 10))
        entry.configure(width=28)
        entry.pack(side=tk.LEFT, padx=(0, 4), ipady=2)
        entry.bind("<Return>", lambda _e: self.find_next_match())
        entry.bind("<Shift-Return>", lambda _e: self.find_prev_match())
        entry.bind("<Escape>", lambda _e: self.close_bar())

        self._make_flat_button(row1, "Prev", self.find_prev_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        self._make_flat_button(row1, "Next", self.find_next_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        count_lbl = tk.Label(row1, text="0 matches", font=("Consolas", 9), bg=t["subtle_bg"], fg=t["text_muted"])
        count_lbl.pack(side=tk.LEFT, padx=6)
        self._make_flat_button(row1, "x", self.close_bar, padx=6, pady=2).pack(side=tk.RIGHT, padx=2)

        row2 = tk.Frame(bar, bg=t["subtle_bg"])
        rep_lbl = tk.Label(row2, text="Replace:", font=("Segoe UI", 9, "bold"), bg=t["subtle_bg"], fg=t["text_primary"])
        rep_lbl.pack(side=tk.LEFT, padx=(2, 4))

        rep_entry = self._make_flat_entry(row2, self._replace_var, font=("Consolas", 10))
        rep_entry.configure(width=28)
        rep_entry.pack(side=tk.LEFT, padx=(0, 4), ipady=2)
        rep_entry.bind("<Return>", lambda _e: self.replace_current_match())
        rep_entry.bind("<Escape>", lambda _e: self.close_bar())

        self._make_flat_button(row2, "Replace", self.replace_current_match, padx=8, pady=2).pack(side=tk.LEFT, padx=2)
        self._make_flat_button(row2, "Replace All", self.replace_all_matches, padx=8, pady=2).pack(side=tk.LEFT, padx=2)

        self._find_bar = bar
        self._find_row = row1
        self._replace_row = row2
        self._find_entry = entry
        self._replace_entry = rep_entry
        self._find_count_label = count_lbl
        return bar

    def set_theme(self, theme: dict) -> None:
        self.theme = theme

    def _set_replace_visible(self, visible: bool) -> None:
        if self._replace_row is None or self._find_row is None:
            return
        if visible:
            self._find_row.pack_configure(pady=(4, 2))
            if not self._replace_row.winfo_manager():
                self._replace_row.pack(fill=tk.X, padx=6, pady=(0, 4))
        else:
            if self._replace_row.winfo_manager():
                self._replace_row.pack_forget()
            self._find_row.pack_configure(pady=(4, 4))
        self._replace_visible = visible

    def _show(self, show_replace: bool) -> None:
        if self._find_bar is None:
            return
        sel_ranges = self.editor.tag_ranges("sel")
        if sel_ranges:
            selected_text = self.editor.get(sel_ranges[0], sel_ranges[1])
            if selected_text and "\n" not in selected_text:
                self._find_var.set(selected_text)

        self._set_replace_visible(show_replace)

        if not self._find_bar.winfo_manager():
            pack_kwargs = {"fill": tk.X}
            if self._anchor_widget is not None and self._anchor_widget.winfo_exists():
                pack_kwargs["before"] = self._anchor_widget
            self._find_bar.pack(**pack_kwargs)

        if show_replace and self._replace_entry is not None and self._replace_entry.winfo_exists():
            self._replace_entry.focus_set()
            self._replace_entry.select_range(0, tk.END)
        elif self._find_entry is not None and self._find_entry.winfo_exists():
            self._find_entry.focus_set()
            self._find_entry.select_range(0, tk.END)

        self._update_find_matches(select_first=True)

    def open_find_bar(self) -> None:
        self._show(show_replace=False)

    def open_replace_bar(self) -> None:
        self._show(show_replace=True)

    def close_bar(self) -> None:
        self.editor.tag_remove("find_match", "1.0", tk.END)
        self.editor.tag_remove("current_find_match", "1.0", tk.END)
        self._find_matches = []
        self._find_idx = -1
        self._set_replace_visible(False)
        if self._find_bar is not None and self._find_bar.winfo_manager():
            self._find_bar.pack_forget()
        self.editor.focus_set()

    def _set_count_text(self, text: str) -> None:
        if self._find_count_label is not None and self._find_count_label.winfo_exists():
            self._find_count_label.config(text=text)
    
    def _compile_query_pattern(self, query: str) -> re.Pattern[str]:
        escaped = re.escape(query)
        if self._match_word_var.get():
            prefix = r"(?<![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", query[0]) else ""
            suffix = r"(?![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", query[-1]) else ""
            escaped = f"{prefix}{escaped}{suffix}"
        flags = 0 if self._case_sensitive_var.get() else re.IGNORECASE
        return re.compile(escaped, flags)
        
    def _update_find_matches(self, select_first: bool = False) -> None:
        self.editor.tag_remove("find_match", "1.0", tk.END)
        self.editor.tag_remove("current_find_match", "1.0", tk.END)
        self._find_matches = []
        self._find_idx = -1
    
        query = self._find_var.get()
        if not query:
            self._set_count_text("0 matches")
            return
    
        source = self.editor.get("1.0", "end-1c")
        pattern = self._compile_query_pattern(query)
    
        for m in pattern.finditer(source):
            start = f"1.0+{m.start()}c"
            end = f"1.0+{m.end()}c"
            self.editor.tag_add("find_match", start, end)
            self._find_matches.append((start, end))
    
        self.editor.tag_raise("find_match")
        self.editor.tag_raise("sel")
        total = len(self._find_matches)
        if total == 0:
            self._set_count_text("0 matches")
            return
    
        if select_first:
            self._find_idx = 0
            self._focus_find_match(0)
        else:
            self._set_count_text(f"{total} matches")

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
        self._set_count_text(f"{idx + 1} of {len(self._find_matches)}")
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
        self._on_text_modified()
        self._update_find_matches(select_first=False)
        if self._find_matches:
            self._focus_find_match(min(idx, len(self._find_matches) - 1))

    def replace_all_matches(self) -> None:
        query = self._find_var.get()
        if not query:
            return
        replacement = self._replace_var.get()
        source = self.editor.get("1.0", "end-1c")
        pattern = self._compile_query_pattern(query)
        new_source, count = pattern.subn(replacement, source)
        if count == 0:
            self._set_count_text("0 matches")
            return
    
        cur = self.editor.index(tk.INSERT)
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", new_source)
        try:
            self.editor.mark_set(tk.INSERT, cur)
        except tk.TclError:
            pass
        self._on_text_modified()
        self._update_find_matches(select_first=False)
        self._set_count_text(f"Replaced {count}")