"""A remote model, OpenAI-compatible, and honest about what it costs.

Everything here speaks the OpenAI shape because that is what every provider
speaks: a base URL, a bearer key, a model name. Two jobs: transcribe audio, and
look at an image. Both are optional, and nothing calls them unless a key is
configured: the local path stays first and there is no silent fallback.

Two rules are enforced in code rather than in a comment. The key never appears
in an error message or a log line: every message that could carry one goes
through `redact`. And every failure says what it was, because "the remote model
did not work" with no reason is how people stop trusting a feature.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from .secrets import Secret, redact

TIMEOUT = 45


class RemoteError(RuntimeError):
    pass


@dataclass
class RemoteResult:
    ok: bool
    detail: str
    text: str = ""


def _post(url: str, key: str, body: bytes, content_type: str) -> tuple[int, str]:
    request = urllib.request.Request(url, data=body, method="POST")
    request.add_header("Content-Type", content_type)
    request.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RemoteError(redact(f"the provider answered {exc.code}: {detail}", key)) from None
    except urllib.error.URLError as exc:
        raise RemoteError(redact(f"could not reach {url}: {exc.reason}", key)) from None
    except Exception as exc:  # pragma: no cover - transport trouble
        raise RemoteError(redact(f"the request failed: {exc}", key)) from None


def _json(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _multipart(fields: dict[str, str], files: dict[str, tuple[str, bytes, str]]) -> tuple[bytes, str]:
    boundary = "----hiss-boundary-7f3a"
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8")
        )
    for name, (filename, data, mime) in files.items():
        parts.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                f"Content-Type: {mime}\r\n\r\n"
            ).encode("utf-8")
            + data
            + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _endpoint(base_url: str, path: str) -> str:
    base = (base_url or "").rstrip("/")
    if not base:
        raise RemoteError("no base URL is configured")
    if not base.startswith(("http://", "https://")):
        raise RemoteError("the base URL must start with http:// or https://")
    return f"{base}{path}"


class RemoteModel:
    def __init__(self, secret: Secret):
        self.secret = secret

    @property
    def configured(self) -> bool:
        return bool(self.secret.key and self.secret.base_url and self.secret.model)

    def test(self) -> RemoteResult:
        """One small request, and the truth about whether it worked."""
        if not self.configured:
            return RemoteResult(False, "a base URL, a key and a model name are all needed")
        url = _endpoint(self.secret.base_url, "/chat/completions")
        body = _json(
            {
                "model": self.secret.model,
                "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
                "max_tokens": 8,
            }
        )
        try:
            status, text = _post(url, self.secret.key, body, "application/json")
        except RemoteError as exc:
            return RemoteResult(False, str(exc))
        try:
            payload = json.loads(text)
            reply = payload["choices"][0]["message"]["content"].strip()
        except Exception:
            return RemoteResult(False, redact(f"the provider answered {status} with something unreadable", self.secret.key))
        return RemoteResult(True, f"the model answered: {reply[:60]}", reply)

    def transcribe(self, wav_bytes: bytes, language: str | None = None) -> RemoteResult:
        """Audio in, text out, through the provider's own transcription endpoint."""
        if not self.configured:
            return RemoteResult(False, "no remote model is configured")
        url = _endpoint(self.secret.base_url, "/audio/transcriptions")
        fields = {"model": self.secret.model}
        if language:
            fields["language"] = language
        body, content_type = _multipart(fields, {"file": ("audio.wav", wav_bytes, "audio/wav")})
        try:
            status, text = _post(url, self.secret.key, body, content_type)
        except RemoteError as exc:
            return RemoteResult(False, str(exc))
        try:
            return RemoteResult(True, "transcribed remotely", json.loads(text).get("text", ""))
        except Exception:
            return RemoteResult(False, redact(f"the provider answered {status} with something unreadable", self.secret.key))

    def describe_image(self, png_bytes: bytes, question: str = "What is in this image?") -> RemoteResult:
        """A camera or screen frame through a vision model."""
        if not self.configured:
            return RemoteResult(False, "no remote model is configured")
        import base64

        url = _endpoint(self.secret.base_url, "/chat/completions")
        encoded = base64.b64encode(png_bytes).decode("ascii")
        body = _json(
            {
                "model": self.secret.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": question},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}},
                        ],
                    }
                ],
                "max_tokens": 200,
            }
        )
        try:
            status, text = _post(url, self.secret.key, body, "application/json")
        except RemoteError as exc:
            return RemoteResult(False, str(exc))
        try:
            reply = json.loads(text)["choices"][0]["message"]["content"]
        except Exception:
            return RemoteResult(False, redact(f"the provider answered {status} with something unreadable", self.secret.key))
        return RemoteResult(True, "described remotely", reply)


NOTICE = (
    "Anything sent to a remote model leaves this computer. The audio and the frames go to the "
    "address above, under the key above, and what that provider does with them is theirs to decide."
)


class RemoteEars:
    """Transcription through the configured endpoint, in the ears' own shape.

    It raises rather than returning empty text, so a failure is reported to the
    person instead of looking like a silent room.
    """

    def __init__(self, model: RemoteModel, language: str | None = None):
        self.model = model
        self.language = language

    def transcribe(self, audio, language: str | None = None, beam_size: int | None = None):
        import io
        import wave

        import numpy as np

        from .audio.asr import Transcript

        samples = np.asarray(audio, dtype=np.float32).reshape(-1)
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(16000)
            handle.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
        result = self.model.transcribe(buffer.getvalue(), self.language or language)
        if not result.ok:
            raise RuntimeError(result.detail)
        return Transcript(
            text=result.text.strip(),
            language=self.language or language or "und",
            seconds=0.0,
            audio_seconds=samples.size / 16000,
        )
