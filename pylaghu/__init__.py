# pylaghu/__init__.py
__version__ = "1.0.1"

from .gui import PyLaghuIDE, main

__all__ = ["__version__", "PyLaghuIDE", "main"]


# UPDATE VERSION
# 1. Update __version__ in pylaghu/__init__.py
# -> Change __version__ from "1.0.0" to your next version (for example, "1.0.1" or "1.1.0")
# 2. Stage, commit, and push (Commit and push to GitHub)
# -> git add .
# -> git commit -m "Release v1.0.1: modularize IDE, right-hand console, editor context menu"
# -> git tag -a v1.0.1 -m "Release v1.0.1"
# -> git push origin main --tags