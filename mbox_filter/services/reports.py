from __future__ import annotations

from pathlib import Path

from mbox_filter.models import ExportResult, MoveResult, ScanSummary, SortConfig, SortResult, SortRule


def format_scan_summary(summary: ScanSummary) -> str:
    lines = [
        f"Source: {summary.source}",
        f"Source size: {summary.source_bytes:,} bytes",
        f"Messages scanned: {summary.total_messages}",
        "",
        "Discovered tags:",
    ]
    if not summary.tags:
        lines.append("  (none found)")
    else:
        for tag in summary.tags:
            lines.append(f"  - {tag.display_name}: {tag.count}")
    return "\n".join(lines)


def format_export_review(summary: ScanSummary, destination: Path, excluded_tags: set[str]) -> str:
    lines = [
        "Convert mbox to .eml",
        f"Source: {summary.source}",
        f"Source size: {summary.source_bytes:,} bytes",
        f"Destination: {destination}",
        f"Messages detected: {summary.total_messages}",
        f"Excluded tags: {', '.join(sorted(excluded_tags)) or '(none)'}",
        "",
        "Folders will be created by tag, with untagged messages going to an 'untagged' folder.",
        "The source mbox is processed sequentially for large-archive safety.",
    ]
    return "\n".join(lines)


def format_export_result(result: ExportResult) -> str:
    lines = [
        "Export complete",
        f"Source: {result.source}",
        f"Destination: {result.destination}",
        f"Messages scanned: {result.scanned}",
        f"Messages written: {result.written}",
        "",
        "Written by folder:",
    ]
    for folder, count in sorted(result.counts_by_folder.items()):
        lines.append(f"  - {folder}: {count}")
    if result.errors:
        lines.extend(["", "Errors:"])
        lines.extend(f"  - {error}" for error in result.errors[:10])
    return "\n".join(lines)


def format_rules(rules: list[SortRule]) -> str:
    if not rules:
        return "No rules defined yet."
    return "\n".join(
        f"{index}. {rule.target} <= {', '.join(rule.display_tags)}"
        for index, rule in enumerate(rules, start=1)
    )


def format_sort_review(summary: ScanSummary, config: SortConfig) -> str:
    lines = [
        "Sort mbox by tag rules",
        f"Source: {summary.source}",
        f"Source size: {summary.source_bytes:,} bytes",
        f"Messages detected: {summary.total_messages}",
        f"Excluded tags: {', '.join(sorted(config.excluded_tags)) or '(none)'}",
        f"Existing target policy: {config.existing_policy}",
        "",
        "Rules:",
        format_rules(config.rules),
        "",
        "The source mbox is processed sequentially for large-archive safety.",
    ]
    return "\n".join(lines)


def format_sort_result(result: SortResult) -> str:
    lines = [
        "Sort complete",
        f"Source: {result.source}",
        f"Messages scanned: {result.scanned}",
        f"Messages matched: {result.matched}",
        f"Messages unmatched: {result.unmatched}",
        "",
        "Written by target:",
    ]
    for target, count in sorted(result.counts_by_target.items()):
        lines.append(f"  - {target}: {count}")
    if result.errors:
        lines.extend(["", "Errors:"])
        lines.extend(f"  - {error}" for error in result.errors[:10])
    return "\n".join(lines)


def format_move_review(source: Path, destination: Path, domain: str, recursive: bool, dry_run: bool, pattern: str | None) -> str:
    lines = [
        "Move .eml files by Delivered-To",
        f"Source folder: {source}",
        f"Destination folder: {destination}",
        f"Domain: {domain}",
        f"Recursive: {'yes' if recursive else 'no'}",
        f"Dry run: {'yes' if dry_run else 'no'}",
    ]
    if pattern:
        lines.append(f"Custom regex: {pattern}")
    return "\n".join(lines)


def format_move_result(result: MoveResult) -> str:
    lines = [
        "Move complete",
        f"Source folder: {result.source}",
        f"Destination folder: {result.destination}",
        f"Scanned: {result.scanned}",
        f"Matched: {result.moved}",
        f"Kept: {result.kept}",
    ]
    if result.dry_run:
        lines.append("Dry run: no files were moved.")
    if result.errors:
        lines.extend(["", "Errors:"])
        lines.extend(f"  - {error}" for error in result.errors[:10])
    return "\n".join(lines)
