"""Core data types shared by loaders, checks and reports."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class DialogueEntry:
    id: str
    speaker: str
    text: str
    translation: str | None = None  # None means no translation field at all
    next: str | None = None
    choices: tuple[str, ...] = ()  # target ids of player choices
    end: bool = False
    start: bool = False

    @property
    def targets(self) -> tuple[str, ...]:
        """Ids this entry can lead to."""
        return ((self.next,) if self.next else ()) + self.choices


@dataclass(frozen=True)
class Issue:
    entry_id: str
    severity: Severity
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "entry_id": self.entry_id,
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
        }
