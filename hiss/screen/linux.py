"""Reading the focused window on Linux through AT-SPI.

Windows is the target; this exists so Hiss can be developed and tested on the
machine that builds it. It reads the same shape of tree: names, roles,
rectangles.
"""

from __future__ import annotations

from .tree import Control, Snapshot


def _atspi():
    try:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        return Atspi
    except Exception:
        return None


def available() -> bool:
    Atspi = _atspi()
    if Atspi is None:
        return False
    try:
        return Atspi.get_desktop(0) is not None
    except Exception:
        return False


def read(max_depth: int = 8, max_controls: int = 80) -> Snapshot:
    Atspi = _atspi()
    if Atspi is None:
        return Snapshot(backend="atspi", note="AT-SPI is not available", code="no_a11y")
    desktop = Atspi.get_desktop(0)
    frame = _active_frame(Atspi, desktop)
    if frame is None:
        return Snapshot(backend="atspi", note="no focused window", code="no_window")

    out: list[Control] = []
    visited = 0
    stack = [(frame, 0)]
    while stack and len(out) < max_controls and visited < max_controls * 6:
        node, depth = stack.pop()
        visited += 1
        try:
            name = node.get_name() or ""
        except Exception:
            name = ""
        try:
            role = node.get_role_name() or "element"
        except Exception:
            role = "element"
        x = y = w = h = 0
        try:
            ext = node.get_extents(Atspi.CoordType.SCREEN)
            x, y, w, h = int(ext.x), int(ext.y), int(ext.width), int(ext.height)
        except Exception:
            pass
        enabled = True
        try:
            enabled = node.get_state().contains(Atspi.StateType.ENABLED)
        except Exception:
            pass
        out.append(
            Control(
                depth=depth,
                name=name.strip(),
                role=str(role).replace("-", " ").title().replace(" ", ""),
                x=x,
                y=y,
                w=w,
                h=h,
                enabled=bool(enabled),
                focused=(depth == 0),
            )
        )
        if depth + 1 < max_depth:
            try:
                count = node.get_child_count()
            except Exception:
                count = 0
            for index in range(count - 1, -1, -1):
                try:
                    child = node.get_child_at_index(index)
                except Exception:
                    continue
                if child is not None:
                    stack.append((child, depth + 1))

    title = ""
    app = ""
    try:
        title = frame.get_name() or ""
        app = frame.get_application().get_name() or ""
    except Exception:
        pass
    return Snapshot(window=title, app=app, controls=out, backend="atspi")


def _active_frame(Atspi, desktop):
    """The window with keyboard focus, wherever it lives."""
    for app_index in range(_count(desktop)):
        try:
            app = desktop.get_child_at_index(app_index)
        except Exception:
            continue
        for frame_index in range(_count(app)):
            try:
                frame = app.get_child_at_index(frame_index)
            except Exception:
                continue
            try:
                state = frame.get_state()
                if state.contains(Atspi.StateType.ACTIVE) and not state.contains(Atspi.StateType.ICONIFIED):
                    return frame
            except Exception:
                continue
    return None


def _count(node) -> int:
    try:
        return int(node.get_child_count())
    except Exception:
        return 0
