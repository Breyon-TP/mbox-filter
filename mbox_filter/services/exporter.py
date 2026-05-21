from __future__ import annotations

from collections import Counter
from pathlib import Path

from mbox_filter.models import ExportConfig, ExportResult
from mbox_filter.services.filenames import build_message_filename, sanitize_fragment, unique_path
from mbox_filter.services.streaming_mbox import iter_mbox_records
from mbox_filter.services.tags import choose_primary_tag, extract_tags


def export_mbox_to_eml(config: ExportConfig) -> ExportResult:
    config.destination.mkdir(parents=True, exist_ok=True)

    written = 0
    scanned = 0
    errors: list[str] = []
    counts: Counter[str] = Counter()

    for record in iter_mbox_records(config.source):
        scanned = record.index
        try:
            message = record.as_message()
            tag = choose_primary_tag(extract_tags(message), config.excluded_tags)
            folder_name = sanitize_fragment(tag, fallback="untagged")
            target_dir = config.destination / folder_name
            target_dir.mkdir(parents=True, exist_ok=True)

            filename = build_message_filename(message, scanned)
            target_path = unique_path(target_dir / filename)
            with target_path.open("wb") as handle:
                handle.write(record.message_bytes)

            written += 1
            counts[str(target_dir)] += 1
        except Exception as exc:
            errors.append(f"Message {scanned}: {exc}")

    return ExportResult(
        source=config.source,
        destination=config.destination,
        scanned=scanned,
        written=written,
        counts_by_folder=dict(counts),
        errors=errors,
    )
