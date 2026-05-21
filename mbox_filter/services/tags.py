from __future__ import annotations

from collections.abc import Iterable
from email.message import Message


TAG_HEADERS = ("X-Gmail-Labels", "Keywords", "X-Keywords")


def normalize_tag(tag: str) -> str:
    return " ".join(tag.strip().split()).lower()


def split_header_tags(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def extract_tags(message: Message) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()

    for header_name in TAG_HEADERS:
        for header_value in message.get_all(header_name, []):
            for tag in split_header_tags(header_value):
                normalized = normalize_tag(tag)
                if normalized and normalized not in seen:
                    tags.append(tag)
                    seen.add(normalized)

    return tags


def parse_excluded_tags(raw_value: str) -> set[str]:
    parts: list[str] = []
    for fragment in raw_value.replace("\n", ",").split(","):
        fragment = fragment.strip()
        if fragment:
            parts.append(fragment)
    return {normalize_tag(tag) for tag in parts}


def filter_tags(tags: Iterable[str], excluded_tags: set[str]) -> list[str]:
    return [tag for tag in tags if normalize_tag(tag) not in excluded_tags]


def choose_primary_tag(tags: Iterable[str], excluded_tags: set[str]) -> str:
    for tag in tags:
        if normalize_tag(tag) not in excluded_tags:
            return tag
    return "untagged"
