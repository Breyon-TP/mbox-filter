from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_EXCLUDED_TAGS = ("spam", "trash")


@dataclass(slots=True)
class TagCount:
    display_name: str
    normalized_name: str
    count: int


@dataclass(slots=True)
class ScanSummary:
    source: Path
    source_bytes: int
    total_messages: int
    tags: list[TagCount] = field(default_factory=list)


@dataclass(slots=True)
class ExportConfig:
    source: Path
    destination: Path
    excluded_tags: set[str]


@dataclass(slots=True)
class ExportResult:
    source: Path
    destination: Path
    scanned: int
    written: int
    counts_by_folder: dict[str, int]
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SortRule:
    target: Path
    display_tags: tuple[str, ...]
    normalized_tags: tuple[str, ...]


@dataclass(slots=True)
class SortConfig:
    source: Path
    rules: list[SortRule]
    excluded_tags: set[str]
    existing_policy: str


@dataclass(slots=True)
class SortResult:
    source: Path
    scanned: int
    matched: int
    unmatched: int
    counts_by_target: dict[str, int]
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MoveConfig:
    source: Path
    destination: Path
    domain: str
    recursive: bool
    dry_run: bool
    pattern: str | None = None


@dataclass(slots=True)
class MoveResult:
    source: Path
    destination: Path
    scanned: int
    moved: int
    kept: int
    dry_run: bool
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SessionState:
    values: dict[str, str] = field(default_factory=dict)
