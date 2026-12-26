"""The screen sense, against a real window, on Windows only.

This is the one claim in the first slice that cannot be checked on a build
machine, so it is checked on Windows in CI: open a real program, read the
focused window, and insist that Hiss comes back with named controls rather
than an empty list.
"""

from __future__ import annotations

import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


def test_reads_a_real_window():
    from hiss.screen import windows

    if not windows.available():
        pytest.skip("uiautomation is not installed")

    editor = subprocess.Popen(["notepad.exe"])
    try:
        deadline = time.time() + 15
        snapshot = None
        while time.time() < deadline:
            snapshot = windows.read(window="Notepad")
            if snapshot.controls and any(control.name for control in snapshot.controls):
                break
            time.sleep(1.0)
        assert snapshot is not None
        assert snapshot.controls, f"no controls read from Notepad: {snapshot.note}"
        assert any(control.name for control in snapshot.controls), "no control had a name"
        assert snapshot.window, "the window title was empty"
        # Without this the test could pass by reading whatever window happened to
        # be focused, which would prove nothing about reading the program we opened.
        assert "notepad" in (snapshot.window + " " + snapshot.app).lower(), (
            f"read the wrong window: {snapshot.window!r} / {snapshot.app!r}"
        )
    finally:
        editor.terminate()
