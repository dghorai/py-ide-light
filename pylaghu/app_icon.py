# -*- coding: utf-8 -*-
from pathlib import Path
import sys
import tkinter as tk


def resource_path(relative_path: str | Path) -> Path:
    """Resolve bundled asset paths consistently in both dev and PyInstaller builds."""
    rel = Path(relative_path)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS)
        # Strip leading '..' so '../docs/app_icon.png' finds '<_MEIPASS>/docs/app_icon.png'
        parts = [p for p in rel.parts if p not in ("", ".", "..")]
        return base_dir.joinpath(*parts)

    base_dir = Path(__file__).resolve().parent
    candidate = (base_dir / rel).resolve()
    if candidate.exists():
        return candidate

    # Fallback: check repo root (one level up from package folder like pylaghu/)
    repo_candidate = (base_dir.parent / rel).resolve()
    return repo_candidate if repo_candidate.exists() else candidate


def apply_window_icon(window: tk.Misc, icon_rel_path: str) -> None:
    """Set the Tkinter window/title-bar icon safely, printing a warning on failure."""
    icon_file = resource_path(icon_rel_path)
    if not icon_file.exists():
        print(f"Warning: Window icon not found at '{icon_file}'.", file=sys.stderr)
        return

    suffix = icon_file.suffix.lower()
    try:
        if suffix == ".png":
            img = tk.PhotoImage(file=str(icon_file))
            # Keep a reference on the window so Tk does not garbage-collect the image
            window._window_icon_ref = img  # type: ignore[attr-defined]
            window.iconphoto(True, img)
        elif suffix == ".ico" and sys.platform.startswith("win"):
            window.iconbitmap(default=str(icon_file))
        else:
            print(
                f"Warning: Unsupported window icon format '{suffix}' for '{icon_file.name}'. "
                "Use a .png file (or .ico on Windows).",
                file=sys.stderr,
            )
    except tk.TclError as exc:
        print(
            f"Warning: Failed to load window icon '{icon_file}': {exc}.",
            file=sys.stderr,
        )