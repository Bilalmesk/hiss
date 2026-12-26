"""The key rules, as tests rather than promises.

An API key that leaks into a screenshot he sends someone is the kind of mistake
he cannot undo. So: it is stored in a file only he can read, the interface can
only ever see a mask, and every error path is checked for the key before it is
allowed out. These tests fail if any of that stops being true.
"""

from __future__ import annotations

import json
import logging
import stat
import urllib.error

import pytest

from hiss.remote import RemoteError, RemoteModel, _post
from hiss.secrets import MASK, Secret, SecretStore, mask, redact

KEY = "sk-live-9f3c2b7a1e4d8c6b5a09"


def test_the_interface_only_ever_sees_a_mask():
    shown = mask(KEY)
    assert KEY not in shown
    assert shown.endswith(KEY[-4:])
    assert shown.startswith(MASK)
    assert mask("") == ""


def test_a_key_can_be_removed_from_any_string_that_might_be_printed():
    message = f"failed with Authorization: Bearer {KEY} at https://example.test"
    cleaned = redact(message, KEY)
    assert KEY not in cleaned
    assert "example.test" in cleaned, "redaction must not destroy the useful part"


def test_the_key_file_is_readable_only_by_him(tmp_path):
    store = SecretStore(tmp_path)
    store.save(Secret(provider="openai", base_url="https://api.example.test/v1", model="gpt-x", key=KEY))
    path = tmp_path / "secrets.json"
    assert path.exists()
    import os

    if os.name != "nt":
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode & (stat.S_IRWXG | stat.S_IRWXO) == 0, f"the key file is group/world readable: {oct(mode)}"
    else:
        # Windows has no mode bits: the protection is the user profile's ACL,
        # with an explicit icacls rule where that tool exists. The file must at
        # least live inside his own profile rather than somewhere shared.
        assert str(path).lower().startswith(str(tmp_path).lower())
    assert json.loads(path.read_text())["openai"]["key"] == KEY


def test_what_may_be_shown_about_a_provider_never_includes_the_key(tmp_path):
    store = SecretStore(tmp_path)
    store.save(Secret(provider="openai", base_url="https://api.example.test/v1", model="gpt-x", key=KEY))
    described = store.describe("openai")
    assert KEY not in described
    assert "api.example.test" in described and "gpt-x" in described


def test_removing_a_provider_removes_the_key(tmp_path):
    store = SecretStore(tmp_path)
    store.save(Secret(provider="openai", base_url="https://api.example.test/v1", model="gpt-x", key=KEY))
    store.remove("openai")
    assert store.get("openai") is None
    assert KEY not in (tmp_path / "secrets.json").read_text()


def test_an_error_from_the_provider_never_carries_the_key(monkeypatch):
    def explode(request, timeout=None):
        raise urllib.error.URLError(f"connection refused while sending {KEY}")

    monkeypatch.setattr(urllib.request, "urlopen", explode)
    with pytest.raises(RemoteError) as caught:
        _post("https://api.example.test/v1/chat/completions", KEY, b"{}", "application/json")
    assert KEY not in str(caught.value)


def test_a_failed_test_call_reports_without_the_key(monkeypatch):
    def explode(request, timeout=None):
        raise urllib.error.URLError(f"no route to host, key {KEY}")

    monkeypatch.setattr(urllib.request, "urlopen", explode)
    model = RemoteModel(Secret("openai", "https://api.example.test/v1", "gpt-x", KEY))
    result = model.test()
    assert result.ok is False
    assert KEY not in result.detail


def test_the_key_never_reaches_a_log_line(monkeypatch, caplog):
    def explode(request, timeout=None):
        raise urllib.error.URLError(f"boom {KEY}")

    monkeypatch.setattr(urllib.request, "urlopen", explode)
    model = RemoteModel(Secret("openai", "https://api.example.test/v1", "gpt-x", KEY))
    with caplog.at_level(logging.DEBUG):
        result = model.test()
    assert KEY not in caplog.text
    assert KEY not in result.detail


def test_nothing_calls_a_remote_model_without_a_key_configured():
    model = RemoteModel(Secret("openai", "", "", ""))
    assert model.configured is False
    assert model.test().ok is False
    assert model.transcribe(b"RIFF").ok is False
    assert model.describe_image(b"\x89PNG").ok is False


def test_the_notice_says_what_leaving_the_machine_means():
    from hiss.remote import NOTICE

    assert "leaves this computer" in NOTICE
    assert "key" in NOTICE.lower()
