"""Acting on a real program, on Windows, in CI.

Open Notepad, focus it, put text in it, read it back, close it. That is the
smallest run that proves the five actions are real rather than described, and a
person can watch it happen on a machine.
"""

from __future__ import annotations

import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


def test_notepad_round_trip():
    from hiss.actions import Action, Actor, Approval, WindowsDriver
    from hiss.screen import windows

    if not windows.available():
        pytest.skip("uiautomation is not installed")

    editor = subprocess.Popen(["notepad.exe"])
    try:
        time.sleep(3.0)
        # Pinned to Notepad: on a build runner the agent's console keeps the
        # focus, and a test that depends on the runner's focus tests the runner.
        driver = WindowsDriver(window="Notepad")
        actor = Actor(driver, Approval(lambda plan: True))

        focused = actor.run(Action("focus_window", target="Notepad"))
        assert focused.ok, focused.message

        # The window is focused; the text area still needs the caret in it.
        actor.run(Action("click_control", target="Text editor"))

        typed = actor.run(Action("type_text", text="hiss typed this"))
        assert typed.ok, typed.message

        snapshot = driver.snapshot()
        assert "hiss typed this" in snapshot.window or any(
            "hiss typed this" in control.name for control in snapshot.controls
        ), "the text is not in the window after typing it"
    finally:
        editor.terminate()
