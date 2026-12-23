# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path
import tkinter as tk


class OpenDefn:
    def _jump_to_line(self, line_no: int) -> None:
        if line_no < 1:
            return
        index = f"{line_no}.0"
        self.editor.mark_set(tk.INSERT, index)
        self.editor.see(index)

    def _load_or_get_file_content(self, file_path: Path) -> str | None:
        if file_path in self.open_tabs:
            return self.open_tabs[file_path]["content"]
        try:
            return file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def _open_definition_in_editable_tab(self, symbol: str) -> bool:
        source = self.editor.get("1.0", "end-1c")
        current_file = self.current_path.resolve() if self.current_path else None

        found = self._extract_def_snippet(source, symbol)
        target_file: Path | None = current_file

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
                    resolved_mod = mod_file.resolve()
                    mod_source = self._load_or_get_file_content(resolved_mod)
                    if mod_source is None:
                        continue
                    match = self._extract_def_snippet(mod_source, target)
                    if match is not None:
                        found = match
                        target_file = resolved_mod
                        break

        if found is None:
            repo_hit = self._find_symbol_in_repo(symbol)
            if repo_hit is not None:
                mod_file, snippet, start_line = repo_hit
                found = (f"def {symbol.split('.')[-1]}", snippet, start_line)
                target_file = mod_file.resolve()

        if found is None or target_file is None:
            return False

        _kind_label, _snippet, start_line = found

        if target_file not in self.open_tabs:
            full_content = source if target_file == current_file else self._load_or_get_file_content(target_file)
            if full_content is None:
                return False
            self.open_tabs[target_file] = {
                "content": full_content,
                "dirty": False,
                "virtual": False,
                "label": target_file.name,
                "source_path": target_file,
            }

        self.switch_to_file(target_file)
        self._jump_to_line(start_line)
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