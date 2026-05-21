from __future__ import annotations

from collections import Counter
from pathlib import Path

from mbox_filter.models import ScanSummary, TagCount
from mbox_filter.services.streaming_mbox import iter_mbox_records
from mbox_filter.services.tags import extract_tags, normalize_tag


def iter_mbox_messages(source: Path):
    for record in iter_mbox_records(source):
        yield record.as_message()


def scan_mbox(source: Path) -> ScanSummary:
    tag_counts: Counter[str] = Counter()
    display_names: dict[str, str] = {}
    total_messages = 0

    for record in iter_mbox_records(source):
        total_messages = record.index
        message = record.as_message()
        for tag in extract_tags(message):
            normalized = normalize_tag(tag)
            tag_counts[normalized] += 1
            display_names.setdefault(normalized, tag)

    tags = [
        TagCount(display_name=display_names[name], normalized_name=name, count=count)
        for name, count in sorted(tag_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return ScanSummary(source=source, source_bytes=source.stat().st_size, total_messages=total_messages, tags=tags)
