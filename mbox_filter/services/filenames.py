from __future__ import annotations

import re
from email.message import Message
from email.utils import parsedate_to_datetime
from pathlib import Path


INVALID_PATH_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WHITESPACE = re.compile(r"\s+")


def sanitize_fragment(value: str, fallback: str = "item") -> str:
    cleaned = INVALID_PATH_CHARS.sub(" ", value).strip()
    cleaned = WHITESPACE.sub(" ", cleaned)
    cleaned = cleaned.strip(" .")
    return cleaned or fallback


def message_date_fragment(message: Message) -> str:
    date_header = message.get("Date")
    if not date_header:
        return "unknown-date"
    try:
        return parsedate_to_datetime(date_header).strftime("%Y%m%d_%H%M%S")
    except Exception:
        return "unknown-date"


def message_subject_fragment(message: Message) -> str:
    return sanitize_fragment(message.get("Subject", "no-subject"), fallback="no-subject")


def build_message_filename(message: Message, index: int) -> str:
    return f"{message_date_fragment(message)}_{message_subject_fragment(message)}_{index:06d}.eml"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    counter = 2
    while True:
        candidate = path.with_name(f"{path.stem}_dup{counter}{path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1
