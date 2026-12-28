"""Reading the focused window on Windows through UI Automation.

This is the sense that makes Hiss useful rather than impressive: the control
tree gives the exact name, role and position of every button on screen, with
no model, no OCR and no guessing. It is also the layer an action will use
later, so it is the same API that presses the button it names.
"""

from __future__ import annotations

from .tree import Control, Snapshot


def available() -> bool:
    if not hasattr(__import__("sys"), "platform"):
        return False
    import sys

    if sys.platform != "win32":
        return False
    try:
        import uiautomation  # noqa: F401
    except Exception:
        return False
    return True


def _role(control) -> str:
    name = getattr(control, "ControlTypeName", "") or ""
    if name.endswith("Control"):
        name = name[: -len("Control")]
    return name or "Element"


def _rect(control) -> tuple[int, int, int, int]:
    try:
        r = control.BoundingRectangle
        return int(r.left), int(r.top), int(r.width()), int(r.height())
    except Exception:
        return 0, 0, 0, 0


def read(max_depth: int = 8, max_controls: int = 80, window: str | None = None) -> Snapshot:
    """The focused window's controls, or a named window's when one is given.

    Naming the window matters on a machine where something else holds focus,
    which includes every build runner: a test that depends on the runner's
    focus is a test of the runner, not of Hiss.
    """
    import uiautomation as auto

    auto.SetGlobalSearchTimeout(0.6)
    if window:
        top = auto.WindowControl(searchDepth=1, SubName=window)
        if not top.Exists(0.6, 0.3):
            return Snapshot(backend="uia", note=f"no window matching {window!r}", code="no_window")
    else:
        focused = auto.GetFocusedControl()
        if focused is None:
            return Snapshot(backend="uia", note="no focused control", code="no_control")
        try:
            top = focused.GetTopLevelControl() or focused
        except Exception:
            top = focused

    out: list[Control] = []
    visited = 0
    stack = [(top, 0)]
    while stack and len(out) < max_controls and visited < max_controls * 6:
        node, depth = stack.pop()
        visited += 1
        x, y, w, h = _rect(node)
        try:
            name = node.Name or ""
        except Exception:
            name = ""
        try:
            enabled = bool(node.IsEnabled)
        except Exception:
            enabled = True
        try:
            offscreen = bool(node.IsOffscreen)
        except Exception:
            offscreen = False
        if not offscreen:
            out.append(
                Control(
                    depth=depth,
                    name=name.strip(),
                    role=_role(node),
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    enabled=enabled,
                    focused=(depth == 0),
                )
            )
        if depth + 1 < max_depth:
            try:
                children = node.GetChildren()
            except Exception:
                children = []
            for child in reversed(children):
                stack.append((child, depth + 1))

    title = ""
    app = ""
    try:
        title = (top.Name or "").strip()
    except Exception:
        pass
    try:
        app = (top.ClassName or "").strip()
    except Exception:
        pass
    return Snapshot(window=title, app=app, controls=out, backend="uia")
