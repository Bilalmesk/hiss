"""Picks whichever screen reader this machine can actually provide."""

from __future__ import annotations

import sys

from .tree import Snapshot


def backend_name() -> str:
    if sys.platform == "win32":
        from . import windows

        return "uia" if windows.available() else "none"
    from . import linux

    return "atspi" if linux.available() else "none"


def read(max_depth: int = 8, max_controls: int = 80, window: str | None = None) -> Snapshot:
    if sys.platform == "win32":
        from . import windows

        if not windows.available():
            return Snapshot(
                backend="none",
                note="UI Automation is unavailable (is uiautomation installed?)",
                code="no_uia",
            )
        try:
            return windows.read(max_depth=max_depth, max_controls=max_controls, window=window)
        except Exception as exc:
            return Snapshot(backend="uia", note=f"could not read the window: {exc}", code="read_failed")
    from . import linux

    if not linux.available():
        return Snapshot(backend="none", note="no accessibility service on this machine", code="no_a11y")
    try:
        return linux.read(max_depth=max_depth, max_controls=max_controls)
    except Exception as exc:
        return Snapshot(backend="atspi", note=f"could not read the window: {exc}", code="read_failed")
