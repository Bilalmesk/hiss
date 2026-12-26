"""The remote ears: transcription through the endpoint, and its failure modes.

A remote model is off unless it is configured and switched on, it says so when
it is switched on without a key rather than quietly going local, and a failure
raises instead of returning an empty string that would look like silence.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from hiss.remote import RemoteEars, RemoteModel
from hiss.secrets import Secret

KEY = "sk-test-2f9a8b7c6d5e4f3a2b1c"


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body
        self.status = 200

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def model(**kwargs) -> RemoteModel:
    return RemoteModel(Secret("openai", "https://api.example.test/v1", "whisper-1", KEY))


def test_transcription_through_the_endpoint(monkeypatch):
    seen = {}

    def fake(request, timeout=None):
        seen["url"] = request.full_url
        seen["body"] = request.data
        seen["headers"] = dict(request.header_items())
        return FakeResponse(json.dumps({"text": "مرحبا أنا حس"}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake)
    ears = RemoteEars(model(), language="ar")
    result = ears.transcribe(np.zeros(16000, dtype=np.float32))

    assert result.text == "مرحبا أنا حس"
    assert seen["url"].endswith("/audio/transcriptions")
    assert b"audio/wav" in seen["body"]
    assert b"whisper-1" in seen["body"]
    assert result.audio_seconds == pytest.approx(1.0)


def test_the_key_goes_in_the_header_and_nowhere_else(monkeypatch):
    seen = {}

    def fake(request, timeout=None):
        seen["headers"] = dict(request.header_items())
        seen["body"] = request.data
        return FakeResponse(json.dumps({"text": "ok"}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake)
    RemoteEars(model()).transcribe(np.zeros(8000, dtype=np.float32))
    assert any(KEY in value for value in seen["headers"].values())
    assert KEY.encode() not in seen["body"]


def test_a_failure_raises_rather_than_looking_like_silence(monkeypatch):
    def explode(request, timeout=None):
        raise OSError(f"connection reset with key {KEY}")

    monkeypatch.setattr("urllib.request.urlopen", explode)
    with pytest.raises(RuntimeError) as caught:
        RemoteEars(model()).transcribe(np.zeros(8000, dtype=np.float32))
    assert KEY not in str(caught.value)


def test_an_unconfigured_model_refuses_and_says_why():
    bare = RemoteModel(Secret("openai", "", "", ""))
    with pytest.raises(RuntimeError) as caught:
        RemoteEars(bare).transcribe(np.zeros(8000, dtype=np.float32))
    assert "no remote model is configured" in str(caught.value)


def test_switching_remote_on_without_a_key_stays_local(tmp_path):
    from hiss.config import Settings
    from hiss.ui.workers import remote_ears_for

    settings = Settings(home=tmp_path, remote_ears=True)
    assert remote_ears_for(settings) is None

    settings.remote_ears = False
    assert remote_ears_for(settings) is None


def test_switching_remote_on_with_a_key_uses_it(tmp_path):
    from hiss.config import Settings
    from hiss.secrets import SecretStore
    from hiss.ui.workers import remote_ears_for

    SecretStore(tmp_path).save(Secret("openai", "https://api.example.test/v1", "whisper-1", KEY))
    settings = Settings(home=tmp_path, remote_ears=True)
    engine = remote_ears_for(settings)
    assert isinstance(engine, RemoteEars)
