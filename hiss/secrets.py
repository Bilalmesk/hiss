"""Keys that never leave the machine, and never appear where they should not.

The rules for a remote model's API key, and the reason this file exists rather
than a line in the settings:

- it is stored on his machine, in a file only he can read;
- it is never rendered back in full in the interface, only as a mask;
- it never appears in a log line, an error message, a screenshot or a commit.

The mask and the redaction are the only ways to get a key out of this module.
Everything that could print a key goes through `redact` first, and the tests
fail if a key comes out of either path in full.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

FILENAME = "secrets.json"
MASK = "\u2022\u2022\u2022\u2022"


@dataclass
class Secret:
    provider: str
    base_url: str = ""
    model: str = ""
    key: str = field(default="", repr=False)


def mask(key: str) -> str:
    """What the interface may show: enough to tell two keys apart, nothing more."""
    if not key:
        return ""
    tail = key[-4:] if len(key) > 8 else ""
    return f"{MASK}{tail}" if tail else MASK


def redact(text: str, *keys: str) -> str:
    """Remove every known key from a string that might be printed."""
    if not text:
        return ""
    out = text
    for key in keys:
        if key and len(key) >= 6:
            out = out.replace(key, MASK)
    return out


def _protect(path: Path) -> None:
    """Make the file readable by him and nobody else.

    On POSIX that is the mode bits. On Windows there are no mode bits to set,
    so the file is protected by the profile's own access control list (only the
    user, SYSTEM and Administrators can read anything under the user profile),
    and an explicit ACL is applied where icacls is available.
    """
    if os.name != "nt":
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except Exception:
            pass
        return
    try:
        import getpass
        import subprocess

        user = getpass.getuser()
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except Exception:
        pass


class SecretStore:
    """One file, readable only by him, holding the keys he typed."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self.path = self.home / FILENAME
        self._secrets: dict[str, Secret] | None = None

    def _load(self) -> dict[str, Secret]:
        if self._secrets is not None:
            return self._secrets
        secrets: dict[str, Secret] = {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            for name, entry in raw.items():
                if isinstance(entry, dict):
                    secrets[name] = Secret(
                        provider=name,
                        base_url=entry.get("base_url", ""),
                        model=entry.get("model", ""),
                        key=entry.get("key", ""),
                    )
        except FileNotFoundError:
            pass
        except Exception:
            # A broken file must not stop the app, and must not be echoed: the
            # parse error could contain a fragment of the key.
            pass
        self._secrets = secrets
        return secrets

    def get(self, provider: str) -> Secret | None:
        return self._load().get(provider)

    def all(self) -> list[Secret]:
        return list(self._load().values())

    def save(self, secret: Secret) -> None:
        secrets = self._load()
        secrets[secret.provider] = secret
        self._secrets = secrets
        self._write(secrets)

    def _write(self, secrets: dict[str, Secret]) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.part")
        tmp.write_text(
            json.dumps(
                {
                    name: {"base_url": s.base_url, "model": s.model, "key": s.key}
                    for name, s in secrets.items()
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        _protect(tmp)
        tmp.replace(self.path)

    def remove(self, provider: str) -> None:
        secrets = self._load()
        if provider not in secrets:
            return
        del secrets[provider]
        self._secrets = secrets
        self._write(secrets)

    def describe(self, provider: str) -> str:
        """What may be shown about a provider: its address, its model, a mask."""
        secret = self.get(provider)
        if secret is None:
            return "not configured"
        return f"{secret.base_url} · {secret.model or 'no model named'} · {mask(secret.key)}"
