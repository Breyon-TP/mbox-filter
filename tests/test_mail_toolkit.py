from __future__ import annotations

import mailbox
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from mbox_filter.models import ExportConfig, MoveConfig, SortConfig, SortRule
from mbox_filter.services.eml_mover import delivered_to_matches, move_eml_by_delivered_to
from mbox_filter.services.exporter import export_mbox_to_eml
from mbox_filter.services.filenames import build_message_filename, sanitize_fragment
from mbox_filter.services.mbox_ops import scan_mbox
from mbox_filter.services.sorter import auto_generate_rules, find_matching_rule, sort_mbox_by_rules
from mbox_filter.services.tags import choose_primary_tag, extract_tags, normalize_tag, parse_excluded_tags


def make_message(subject: str, date_value: str, labels: str, delivered_to: str = "user@example.com") -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["Date"] = date_value
    message["Delivered-To"] = delivered_to
    if labels:
        message["X-Gmail-Labels"] = labels
    message.set_content("hello")
    return message


def write_mbox(path: Path, messages: list[EmailMessage]) -> None:
    box = mailbox.mbox(str(path))
    try:
        for message in messages:
            box.add(message)
        box.flush()
    finally:
        box.close()


class MailToolkitTests(unittest.TestCase):
    def test_extract_tags_prefers_gmail_labels(self) -> None:
        message = make_message(
            "Hello",
            "Tue, 20 May 2026 10:00:00 -0500",
            "Spam,Category Personal,Unread",
        )
        message["Keywords"] = "Ignored,For Now"

        self.assertEqual(
            extract_tags(message),
            ["Spam", "Category Personal", "Unread", "Ignored", "For Now"],
        )

    def test_excluded_tags_remove_spam_and_select_primary(self) -> None:
        tags = ["Spam", "Trash", "Category Personal", "Unread"]
        excluded = parse_excluded_tags("Spam, Trash")

        self.assertEqual(choose_primary_tag(tags, excluded), "Category Personal")

    def test_filename_generation_is_sanitized_and_stable(self) -> None:
        message = make_message(
            "A / tricky : subject?",
            "Tue, 20 May 2026 10:00:00 -0500",
            "Inbox",
        )

        filename = build_message_filename(message, 12)
        self.assertTrue(filename.endswith("_000012.eml"))
        self.assertNotIn("/", filename)
        self.assertNotIn(":", filename)
        self.assertEqual(sanitize_fragment('bad<>:"/\\\\|?*name'), "bad name")

    def test_scan_mbox_counts_tags(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.mbox"
            write_mbox(
                source,
                [
                    make_message("One", "Tue, 20 May 2026 10:00:00 -0500", "Spam,Unread"),
                    make_message("Two", "Tue, 20 May 2026 11:00:00 -0500", "Category Personal,Unread"),
                ],
            )

            summary = scan_mbox(source)
            counts = {tag.display_name: tag.count for tag in summary.tags}

            self.assertEqual(summary.total_messages, 2)
            self.assertEqual(counts["Unread"], 2)
            self.assertEqual(counts["Spam"], 1)

    def test_export_writes_to_tag_folder_and_untagged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.mbox"
            output = Path(temp_dir) / "out"
            write_mbox(
                source,
                [
                    make_message("One", "Tue, 20 May 2026 10:00:00 -0500", "Spam,Category Personal"),
                    make_message("Two", "Tue, 20 May 2026 11:00:00 -0500", ""),
                ],
            )

            result = export_mbox_to_eml(
                ExportConfig(source=source, destination=output, excluded_tags=parse_excluded_tags("Spam, Trash"))
            )

            self.assertEqual(result.written, 2)
            self.assertTrue((output / "Category Personal").exists())
            self.assertTrue((output / "untagged").exists())

    def test_first_rule_wins(self) -> None:
        rules = [
            SortRule(
                target=Path("one.mbox"),
                display_tags=("Inbox",),
                normalized_tags=(normalize_tag("Inbox"),),
            ),
            SortRule(
                target=Path("two.mbox"),
                display_tags=("Important",),
                normalized_tags=(normalize_tag("Important"),),
            ),
        ]

        matched = find_matching_rule(["Inbox", "Important"], rules)
        self.assertIsNotNone(matched)
        self.assertEqual(matched.target, Path("one.mbox"))

    def test_auto_generate_rules_uses_non_excluded_tags(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.mbox"
            output_dir = Path(temp_dir) / "generated"
            write_mbox(
                source,
                [
                    make_message("One", "Tue, 20 May 2026 10:00:00 -0500", "Spam,Category Personal"),
                    make_message("Two", "Tue, 20 May 2026 11:00:00 -0500", "Category Promotions"),
                ],
            )

            summary = scan_mbox(source)
            rules = auto_generate_rules(summary, output_dir, parse_excluded_tags("Spam, Trash"))

            self.assertEqual(len(rules), 2)
            self.assertEqual(rules[0].display_tags, ("Category Personal",))
            self.assertEqual(rules[0].target, output_dir / "Category Personal.mbox")
            self.assertEqual(rules[1].target, output_dir / "Category Promotions.mbox")

    def test_sorter_counts_unmatched_and_existing_policy_replace(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.mbox"
            target = Path(temp_dir) / "sorted.mbox"
            write_mbox(
                source,
                [
                    make_message("One", "Tue, 20 May 2026 10:00:00 -0500", "Inbox,Important"),
                    make_message("Two", "Tue, 20 May 2026 11:00:00 -0500", "Spam"),
                ],
            )

            target.write_text("old data", encoding="utf-8")
            result = sort_mbox_by_rules(
                SortConfig(
                    source=source,
                    rules=[
                        SortRule(
                            target=target,
                            display_tags=("Inbox",),
                            normalized_tags=(normalize_tag("Inbox"),),
                        )
                    ],
                    excluded_tags=parse_excluded_tags("Spam, Trash"),
                    existing_policy="replace",
                )
            )

            self.assertEqual(result.matched, 1)
            self.assertEqual(result.unmatched, 1)
            self.assertTrue(target.exists())
            box = mailbox.mbox(str(target))
            try:
                self.assertEqual(len(box), 1)
            finally:
                box.close()

    def test_sorter_append_policy_keeps_existing_messages(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.mbox"
            target = Path(temp_dir) / "sorted.mbox"
            existing = make_message("Existing", "Tue, 20 May 2026 09:00:00 -0500", "Inbox")
            write_mbox(target, [existing])
            write_mbox(
                source,
                [make_message("New", "Tue, 20 May 2026 10:00:00 -0500", "Inbox")],
            )

            result = sort_mbox_by_rules(
                SortConfig(
                    source=source,
                    rules=[
                        SortRule(
                            target=target,
                            display_tags=("Inbox",),
                            normalized_tags=(normalize_tag("Inbox"),),
                        )
                    ],
                    excluded_tags=parse_excluded_tags("Spam, Trash"),
                    existing_policy="append",
                )
            )

            self.assertEqual(result.matched, 1)
            box = mailbox.mbox(str(target))
            try:
                self.assertEqual(len(box), 2)
            finally:
                box.close()

    def test_delivered_to_matching_and_move_service(self) -> None:
        self.assertTrue(delivered_to_matches(["User@Test.com"], "test.com"))
        self.assertFalse(delivered_to_matches(["User@Test.com"], "elsewhere.com"))

        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source"
            destination = Path(temp_dir) / "dest"
            source.mkdir()
            destination.mkdir()

            message = make_message("Hello", "Tue, 20 May 2026 10:00:00 -0500", "Inbox", delivered_to="person@example.com")
            eml_path = source / "sample.eml"
            eml_path.write_bytes(message.as_bytes())

            result = move_eml_by_delivered_to(
                MoveConfig(
                    source=source,
                    destination=destination,
                    domain="example.com",
                    recursive=False,
                    dry_run=False,
                )
            )

            self.assertEqual(result.moved, 1)
            self.assertTrue((destination / "sample.eml").exists())


if __name__ == "__main__":
    unittest.main()
