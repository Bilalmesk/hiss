"""The shape of what Hiss sees on screen.

Deliberately plain data. A snapshot is a list of controls with a name, a role
and a rectangle, because that is what an assistant needs in order to know
which button it is about to press, and because it can be tested without a
desktop.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Control:
    depth: int
    name: str
    role: str
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    enabled: bool = True
    focused: bool = False

    @property
    def label(self) -> str:
        return self.name or f"({self.role.lower()})"

    @property
    def size(self) -> str:
        if self.w <= 0 or self.h <= 0:
            return ""
        return f"{self.w}x{self.h}"


@dataclass
class Snapshot:
    window: str = ""
    app: str = ""
    controls: list[Control] = field(default_factory=list)
    backend: str = ""
    note: str = ""
    # A short code for the same thing, so the interface can say it in his
    # language while the note keeps the backend's exact words.
    code: str = ""

    @property
    def named(self) -> list[Control]:
        return [c for c in self.controls if c.name]
