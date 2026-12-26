"""What Hiss believes about a window is plain data, so it can be checked here."""

from __future__ import annotations

from hiss.screen.tree import Control, Snapshot


def test_a_control_falls_back_to_its_role_when_it_has_no_name():
    assert Control(depth=0, name="", role="Button").label == "(button)"


def test_named_controls_are_the_ones_an_action_can_use():
    snapshot = Snapshot(
        window="Untitled - Notepad",
        controls=[
            Control(depth=0, name="Text editor", role="Document", w=800, h=600),
            Control(depth=1, name="", role="ScrollBar"),
            Control(depth=1, name="Save", role="Button", enabled=False),
        ],
    )
    assert [c.label for c in snapshot.named] == ["Text editor", "Save"]
    assert snapshot.controls[0].size == "800x600"


def test_a_missing_backend_is_reported_not_hidden():
    snapshot = Snapshot(backend="none", note="no accessibility service on this machine")
    assert snapshot.controls == []
    assert snapshot.note
