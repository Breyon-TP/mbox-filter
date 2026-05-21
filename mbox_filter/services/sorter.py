from __future__ import annotations

from collections import Counter
from pathlib import Path

from mbox_filter.models import SortConfig, SortResult, SortRule
from mbox_filter.models import ScanSummary
from mbox_filter.services.filenames import sanitize_fragment
from mbox_filter.services.streaming_mbox import append_record_to_mbox, iter_mbox_records
from mbox_filter.services.tags import extract_tags, filter_tags, normalize_tag


def find_matching_rule(tags: list[str], rules: list[SortRule]) -> SortRule | None:
    normalized_tags = {normalize_tag(tag) for tag in tags}
    for rule in rules:
        if any(tag in normalized_tags for tag in rule.normalized_tags):
            return rule
    return None


def auto_generate_rules(summary: ScanSummary, output_dir: Path, excluded_tags: set[str]) -> list[SortRule]:
    output_dir.mkdir(parents=True, exist_ok=True)

    rules: list[SortRule] = []
    used_filenames: set[str] = set()

    for tag in summary.tags:
        if tag.normalized_name in excluded_tags:
            continue

        base_name = sanitize_fragment(tag.display_name, fallback="tag")
        filename = f"{base_name}.mbox"
        counter = 2
        while filename.lower() in used_filenames:
            filename = f"{base_name}_{counter}.mbox"
            counter += 1
        used_filenames.add(filename.lower())

        rules.append(
            SortRule(
                target=output_dir / filename,
                display_tags=(tag.display_name,),
                normalized_tags=(tag.normalized_name,),
            )
        )

    return rules


def sort_mbox_by_rules(config: SortConfig) -> SortResult:
    if config.existing_policy not in {"append", "replace"}:
        raise ValueError(f"Unsupported existing target policy: {config.existing_policy}")

    for rule in config.rules:
        rule.target.parent.mkdir(parents=True, exist_ok=True)
        if config.existing_policy == "replace" and rule.target.exists():
            rule.target.unlink()

    counts: Counter[str] = Counter()
    matched = 0
    unmatched = 0
    scanned = 0
    errors: list[str] = []

    for record in iter_mbox_records(config.source):
        scanned = record.index
        try:
            message = record.as_message()
            remaining_tags = filter_tags(extract_tags(message), config.excluded_tags)
            rule = find_matching_rule(remaining_tags, config.rules)
            if rule is None:
                unmatched += 1
                continue

            append_record_to_mbox(rule.target, record)
            counts[str(rule.target)] += 1
            matched += 1
        except Exception as exc:
            errors.append(f"Message {scanned}: {exc}")

    return SortResult(
        source=config.source,
        scanned=scanned,
        matched=matched,
        unmatched=unmatched,
        counts_by_target=dict(counts),
        errors=errors,
    )
