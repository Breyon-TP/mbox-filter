from __future__ import annotations

import os
import re
import shutil
from email import policy
from email.parser import BytesParser
from pathlib import Path

from mbox_filter.models import MoveConfig, MoveResult


def iter_eml_files(root: Path, recursive: bool):
    if recursive:
        for dirpath, _, filenames in os.walk(root):
            for filename in filenames:
                if filename.lower().endswith(".eml"):
                    yield Path(dirpath) / filename
    else:
        for filename in root.iterdir():
            if filename.is_file() and filename.name.lower().endswith(".eml"):
                yield filename


def delivered_to_matches(headers: list[str], domain: str, custom_pattern: str | None = None) -> bool:
    pattern = (
        re.compile(custom_pattern, re.IGNORECASE)
        if custom_pattern
        else re.compile(r"\b[a-z0-9._%+-]+@" + re.escape(domain) + r"\b", re.IGNORECASE)
    )
    return any(header and pattern.search(header) for header in headers)


def move_eml_by_delivered_to(config: MoveConfig) -> MoveResult:
    config.destination.mkdir(parents=True, exist_ok=True)

    scanned = 0
    moved = 0
    errors: list[str] = []

    for scanned, path in enumerate(iter_eml_files(config.source, config.recursive), start=1):
        try:
            with path.open("rb") as handle:
                message = BytesParser(policy=policy.default).parse(handle)

            delivered_headers = message.get_all("Delivered-To", [])
            if not delivered_to_matches(delivered_headers or [], config.domain, config.pattern):
                continue

            target = config.destination / path.name
            if not config.dry_run:
                shutil.move(str(path), str(target))
            moved += 1
        except Exception as exc:
            errors.append(f"{path}: {exc}")

    return MoveResult(
        source=config.source,
        destination=config.destination,
        scanned=scanned,
        moved=moved,
        kept=max(scanned - moved, 0),
        dry_run=config.dry_run,
        errors=errors,
    )
