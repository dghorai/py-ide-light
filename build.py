# -*- coding: utf-8 -*-
"""
Created on Mon Dec 14 23:43:28 2026

@author: Debabrata Ghorai, PhD

This lightweight Python IDE is designed for standalone projects, making it 
ideal when your primary IDEs are already tied to dedicated workspaces.

How to Use It:
1. Update the CONFIG in build.py to match your project's file name, app name, 
and whether it's a GUI (windowed = True) or terminal app (windowed = False).

2. Run the script inside your active virtual environment:
(.venv) .\py-ide-light>python built.py

3. Outputs to dist: 
Your finished executable will appear at .\py-ide-light\dist\pylaghu.exe.


"""

import argparse
import io
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

# ==============================================================================
# DEFAULT CONFIGURATION (Reusable across projects)
# ==============================================================================
CONFIG = {
    "app_name": "pylaghu",
    "entry_script": "app.py",
    "onefile": True,
    "windowed": True,
    "include_platform_suffix": True,  # Appends e.g. _win11_64bit to output name
    "icon": "docs/python_icon.png",  # Supports .ico directly; converts .svg, .png, .jpg, etc.
    "hidden_imports": [
        "tkinter",
        "tkinter.ttk",
        "tkinter.filedialog",
        "tkinter.messagebox",
        "tkinter.scrolledtext",
        "tkinter.simpledialog",
    ],
    # Optional: list of tuples [("assets", "assets")]
    "extra_data": [
        ("docs/app_icon.png", "docs"),
    ],
}
# ==============================================================================


def get_platform_tag() -> str:
    """Builds a clean platform/arch tag such as 'win11_64bit', 'linux_64bit', or 'macos_arm64'."""
    machine = platform.machine().lower()
    if machine in ("amd64", "x86_64"):
        arch_tag = "64bit"
    elif machine in ("arm64", "aarch64"):
        arch_tag = "arm64"
    elif machine in ("i386", "i686", "x86"):
        arch_tag = "32bit"
    else:
        bits = platform.architecture()[0]  # e.g. '64bit' or '32bit'
        arch_tag = f"{machine}_{bits}" if bits else machine

    if sys.platform.startswith("win"):
        win_tag = "win"
        ver_match = re.search(r"\d+\.\d+\.(\d+)", platform.version())
        if ver_match:
            build_num = int(ver_match.group(1))
            if build_num >= 22000:
                win_tag = "win11"
            else:
                release = platform.release().strip()
                win_tag = f"win{release}" if release else "win"
        else:
            release = platform.release().strip()
            if release:
                win_tag = f"win{release}"
        return f"{win_tag}_{arch_tag}"

    if sys.platform == "darwin":
        return f"macos_{arch_tag}"

    os_tag = platform.system().lower() or "app"
    return f"{os_tag}_{arch_tag}"


def resolve_output_name(base_name: str, include_platform_suffix: bool) -> str:
    """Appends the platform/bitness tag to base_name if enabled."""
    if not include_platform_suffix:
        return base_name
    tag = get_platform_tag()
    if base_name.endswith(f"_{tag}"):
        return base_name
    return f"{base_name}_{tag}"


def clean_build_artifacts(root: Path, build_name: str) -> None:
    """Removes leftover build folders and spec files for a clean build."""
    for folder in ("build", "dist"):
        target = root / folder
        if target.exists():
            shutil.rmtree(target)

    spec_file = root / f"{build_name}.spec"
    if spec_file.exists():
        spec_file.unlink()


def ensure_pyinstaller() -> bool:
    """Checks if PyInstaller is installed; installs it if missing."""
    try:
        import PyInstaller  # noqa: F401
        return True
    except ImportError:
        print("PyInstaller not found. Installing...")
        res = subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"])
        return res.returncode == 0


def prepare_icon(root: Path, icon: str) -> Path | None:
    """Resolves an icon path and converts .svg or raster images (.png/.jpg) to .ico on Windows."""
    icon_path = (root / icon).resolve()
    if not icon_path.exists():
        print(f"Warning: Icon not found at {icon_path}, skipping.")
        return None

    suffix = icon_path.suffix.lower()
    if suffix == ".ico":
        return icon_path

    if not sys.platform.startswith("win"):
        print(f"Note: Icon '{icon_path.name}' passed on {platform.system()}.")
        return icon_path

    build_dir = root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    ico_path = build_dir / f"{icon_path.stem}.ico"
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

    try:
        from PIL import Image, ImageOps
    except ImportError:
        print(
            "Warning: Cannot convert icon to .ico because 'Pillow' is not installed. "
            "Install it with: pip install pillow. Skipping icon."
        )
        return None

    try:
        if suffix == ".svg":
            try:
                import cairosvg
            except ImportError:
                print(
                    "Warning: Cannot convert .svg icon because 'cairosvg' is not installed. "
                    "Install it with: pip install cairosvg pillow. Skipping icon."
                )
                return None

            png_bytes = cairosvg.svg2png(
                url=str(icon_path), output_width=256, output_height=256
            )
            base_img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        else:
            img = Image.open(icon_path)
            img = ImageOps.exif_transpose(img).convert("RGBA")
            # Pad non-square images onto a transparent square canvas
            side = max(img.width, img.height)
            base_img = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            offset = ((side - img.width) // 2, (side - img.height) // 2)
            base_img.paste(img, offset)

        resized = [base_img.resize(size, Image.Resampling.LANCZOS) for size in sizes]
        resized[0].save(
            ico_path,
            format="ICO",
            sizes=sizes,
            append_images=resized[1:],
        )
        print(f"Converted {icon_path.name} -> {ico_path}")
        return ico_path
    except Exception as exc:
        print(f"Warning: Failed to convert icon '{icon_path}': {exc}. Skipping icon.")
        return None


def build_executable(
    root: Path,
    app_name: str,
    entry_script: str,
    onefile: bool = True,
    windowed: bool = True,
    include_platform_suffix: bool = True,
    icon: str | None = None,
    hidden_imports: list[str] | None = None,
    extra_data: list[tuple[str, str]] | None = None,
) -> int:
    entry = root / entry_script
    if not entry.exists():
        print(f"Error: {entry} not found.", file=sys.stderr)
        return 1

    if not ensure_pyinstaller():
        print("Error: Failed to install PyInstaller.", file=sys.stderr)
        return 1

    target_name = resolve_output_name(app_name, include_platform_suffix)
    clean_build_artifacts(root, target_name)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--paths",
        str(root),
        "--name",
        target_name,
    ]

    if onefile:
        cmd.append("--onefile")
    if windowed:
        cmd.append("--windowed")

    if icon:
        resolved_icon = prepare_icon(root, icon)
        if resolved_icon is not None:
            cmd.extend(["--icon", str(resolved_icon)])

    for mod in hidden_imports or []:
        cmd.extend(["--hidden-import", mod])

    separator = ";" if os.name == "nt" else ":"
    for src, dest in extra_data or []:
        src_path = root / src
        if src_path.exists():
            cmd.extend(["--add-data", f"{src_path}{separator}{dest}"])
        else:
            print(f"Warning: Data path not found at {src_path}, skipping.")

    cmd.append(str(entry))

    print(
        f"Building '{target_name}' (from '{app_name}') on "
        f"{platform.system()} {platform.release()} ({platform.machine()})..."
    )
    result = subprocess.run(cmd, cwd=root)

    if result.returncode == 0:
        if onefile:
            out_path = root / "dist" / (
                f"{target_name}.exe" if sys.platform.startswith("win") else target_name
            )
        else:
            out_path = root / "dist" / target_name
        print(f"Done. Output created at: {out_path}")

    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build standalone executable with PyInstaller."
    )
    parser.add_argument(
        "--name", default=CONFIG["app_name"], help="Base output executable name"
    )
    parser.add_argument(
        "--entry", default=CONFIG["entry_script"], help="Entry-point Python file"
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="Show console window (overrides windowed)",
    )
    parser.add_argument(
        "--onedir",
        action="store_true",
        help="Build as folder instead of single file",
    )
    parser.add_argument(
        "--no-platform-suffix",
        action="store_true",
        help="Do not append Windows version and bitness to output name",
    )
    parser.add_argument(
        "--icon", default=CONFIG["icon"], help="Relative path to icon file"
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    use_onefile = False if args.onedir else CONFIG["onefile"]
    use_windowed = False if args.console else CONFIG["windowed"]
    use_suffix = False if args.no_platform_suffix else CONFIG["include_platform_suffix"]

    return build_executable(
        root=root,
        app_name=args.name,
        entry_script=args.entry,
        onefile=use_onefile,
        windowed=use_windowed,
        include_platform_suffix=use_suffix,
        icon=args.icon,
        hidden_imports=CONFIG["hidden_imports"],
        extra_data=CONFIG["extra_data"],
    )


if __name__ == "__main__":
    raise SystemExit(main())
