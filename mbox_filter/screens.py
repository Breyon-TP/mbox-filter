from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Generic, TypeVar

from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Checkbox, Footer, Header, Input, Static, TextArea

from mbox_filter.models import (
    DEFAULT_EXCLUDED_TAGS,
    ExportConfig,
    MoveConfig,
    ScanSummary,
    SessionState,
    SortConfig,
    SortRule,
)
from mbox_filter.services.eml_mover import move_eml_by_delivered_to
from mbox_filter.services.exporter import export_mbox_to_eml
from mbox_filter.services.mbox_ops import scan_mbox
from mbox_filter.services.reports import (
    format_export_result,
    format_export_review,
    format_move_result,
    format_move_review,
    format_rules,
    format_scan_summary,
    format_sort_result,
    format_sort_review,
)
from mbox_filter.services.sorter import auto_generate_rules, sort_mbox_by_rules
from mbox_filter.services.tags import parse_excluded_tags

T = TypeVar("T")


def resolve_path(raw_value: str) -> Path:
    return Path(raw_value.strip()).expanduser().resolve()


class ConfirmScreen(ModalScreen[bool]):
    def __init__(self, title: str, body: str) -> None:
        super().__init__()
        self.title = title
        self.body = body

    def compose(self):
        yield Static(self.title, classes="dialog-title")
        yield Static(self.body, classes="dialog-body")
        with Horizontal(classes="dialog-buttons"):
            yield Button("Cancel", id="cancel")
            yield Button("Continue", id="confirm", variant="success")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm")


class ExistingTargetPolicyScreen(ModalScreen[str | None]):
    def __init__(self, existing_targets: list[Path]) -> None:
        super().__init__()
        self.existing_targets = existing_targets

    def compose(self):
        lines = ["The following output mbox files already exist:", ""]
        lines.extend(f"  - {path}" for path in self.existing_targets)
        lines.extend(
            [
                "",
                "Choose whether to append to them or replace them before the run starts.",
            ]
        )
        yield Static("Existing Output Files", classes="dialog-title")
        yield Static("\n".join(lines), classes="dialog-body")
        with Horizontal(classes="dialog-buttons"):
            yield Button("Cancel", id="cancel")
            yield Button("Append", id="append", variant="primary")
            yield Button("Replace", id="replace", variant="warning")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
        else:
            self.dismiss(event.button.id)


class BusyScreen(Screen, Generic[T]):
    EXECUTOR = ThreadPoolExecutor(max_workers=1)

    def __init__(self) -> None:
        super().__init__()
        self._future: Future[T] | None = None
        self._poll_timer = None
        self._completion: Callable[[T], None] | None = None

    @property
    def session(self) -> SessionState:
        return self.app.session  # type: ignore[attr-defined]

    def set_status(self, text: str) -> None:
        self.query_one("#status", Static).update(text)

    def set_preview(self, text: str) -> None:
        self.query_one("#preview", Static).update(text)

    def set_rules_preview(self, text: str) -> None:
        try:
            self.query_one("#rules-preview", Static).update(text)
        except Exception:
            return

    def set_busy(self, busy: bool) -> None:
        for button in self.query(Button):
            button.disabled = busy

    def run_background(
        self,
        status_text: str,
        job: Callable[[], T],
        on_complete: Callable[[T], None],
    ) -> None:
        if self._future and not self._future.done():
            return

        self.set_busy(True)
        self.set_status(status_text)
        self._completion = on_complete
        self._future = self.EXECUTOR.submit(job)
        self._poll_timer = self.set_interval(0.2, self._poll_future)

    def _poll_future(self) -> None:
        if self._future is None or not self._future.done():
            return

        if self._poll_timer is not None:
            self._poll_timer.stop()
            self._poll_timer = None

        self.set_busy(False)
        try:
            result = self._future.result()
        except Exception as exc:
            self.set_status(f"Error: {exc}")
            return

        self.set_status("Ready.")
        if self._completion is not None:
            self._completion(result)


class HomeScreen(Screen):
    def compose(self):
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            yield Static("Mail Toolkit", classes="hero-title")
            yield Static(
                "Choose a tool. The app keeps your recent paths for this session and shows a review step before it writes anything.",
                classes="hero-copy",
            )
            with Horizontal(classes="menu-row"):
                yield Button("Convert mbox to .eml", id="open-export", variant="primary")
                yield Button("Sort mbox by tags", id="open-sort", variant="primary")
                yield Button("Move .eml by Delivered-To", id="open-move", variant="primary")
            yield Static(
                "Tips:\n"
                "- The mbox tools read Gmail-style labels from X-Gmail-Labels first.\n"
                "- Spam and Trash are excluded by default in the new mbox workflows.\n"
                "- Relative output paths are resolved to full local paths.",
                classes="panel",
            )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open-export":
            self.app.push_screen(ExportScreen())
        elif event.button.id == "open-sort":
            self.app.push_screen(SortScreen())
        elif event.button.id == "open-move":
            self.app.push_screen(MoveScreen())


class ExportScreen(BusyScreen):
    def __init__(self) -> None:
        super().__init__()
        self.scan_summary: ScanSummary | None = None

    def compose(self):
        excluded_default = self.session.values.get("export_excluded", "Spam, Trash")
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            yield Static("Convert mbox to .eml", classes="screen-title")
            yield Static(
                "Scan an mbox file, review the discovered tags, adjust exclusions, and export each message into a tag-based folder.",
                classes="screen-copy",
            )
            yield Input(value=self.session.values.get("export_source", ""), placeholder="Path to source .mbox", id="source")
            yield Input(value=self.session.values.get("export_destination", ""), placeholder="Destination folder for .eml files", id="destination")
            yield TextArea(text=excluded_default, id="excluded", language=None)
            with Horizontal(classes="button-row"):
                yield Button("Back", id="back")
                yield Button("Scan Tags", id="scan", variant="primary")
                yield Button("Review Export", id="review", variant="success")
            yield Static("Ready.", id="status", classes="status")
            yield Static("No scan results yet.", id="preview", classes="panel")
        yield Footer()

    def _read_config_inputs(self) -> tuple[Path, Path, set[str]]:
        source = resolve_path(self.query_one("#source", Input).value)
        destination = resolve_path(self.query_one("#destination", Input).value)
        excluded_tags = parse_excluded_tags(self.query_one("#excluded", TextArea).text)
        return source, destination, excluded_tags

    def _remember_inputs(self) -> None:
        self.session.values["export_source"] = self.query_one("#source", Input).value
        self.session.values["export_destination"] = self.query_one("#destination", Input).value
        self.session.values["export_excluded"] = self.query_one("#excluded", TextArea).text

    def _validate_inputs(self) -> tuple[Path, Path, set[str]] | None:
        source_raw = self.query_one("#source", Input).value.strip()
        destination_raw = self.query_one("#destination", Input).value.strip()
        if not source_raw or not destination_raw:
            self.set_status("Enter both the source mbox path and destination folder.")
            return None

        source, destination, excluded_tags = self._read_config_inputs()
        if not source.exists():
            self.set_status("Source mbox file does not exist.")
            return None

        self._remember_inputs()
        return source, destination, excluded_tags

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        validated = self._validate_inputs()
        if validated is None:
            return

        source, destination, excluded_tags = validated
        if event.button.id == "scan":
            self.run_background(
                "Scanning tags...",
                lambda: scan_mbox(source),
                self._scan_complete,
            )
        elif event.button.id == "review":
            if self.scan_summary is None or self.scan_summary.source != source:
                self.set_status("Scan the source mbox first so you can review the tag summary.")
                return
            review_text = format_export_review(self.scan_summary, destination, excluded_tags)
            self.app.push_screen(ConfirmScreen("Review Export", review_text), self._confirm_export)

    def _scan_complete(self, summary: ScanSummary) -> None:
        self.scan_summary = summary
        self.set_preview(format_scan_summary(summary))

    def _confirm_export(self, confirmed: bool) -> None:
        if not confirmed:
            self.set_status("Export cancelled.")
            return

        validated = self._validate_inputs()
        if validated is None:
            return
        source, destination, excluded_tags = validated
        config = ExportConfig(source=source, destination=destination, excluded_tags=excluded_tags)
        self.run_background(
            "Exporting messages...",
            lambda: export_mbox_to_eml(config),
            lambda result: self.set_preview(format_export_result(result)),
        )


class SortScreen(BusyScreen):
    def __init__(self) -> None:
        super().__init__()
        self.scan_summary: ScanSummary | None = None
        self.rules: list[SortRule] = []
        self.rule_enabled: list[bool] = []
        self.existing_policy = "append"

    def compose(self):
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            yield Static("Sort mbox by Tags", classes="screen-title")
            yield Static(
                "Enter the source mbox path, scan its tags, review the generated tags, uncheck any tags you do not want, and then run the sort.",
                classes="screen-copy",
            )
            yield Input(value=self.session.values.get("sort_source", ""), placeholder="Path to source .mbox", id="source")
            yield TextArea(text=self.session.values.get("sort_excluded", "Spam, Trash"), id="excluded", language=None)
            yield Static("Generated output folder", classes="subheading")
            yield Input(
                value=self.session.values.get("sort_auto_output", ""),
                placeholder="Optional folder for generated .mbox files; defaults next to the source mbox",
                id="auto_output",
            )
            yield Static("Step 1: scan and auto-generate rules", classes="subheading")
            with Horizontal(classes="button-row"):
                yield Button("Scan + Generate Rules", id="auto-generate", variant="primary")
            yield Static("Step 2: choose which generated tags to keep", classes="subheading")
            with Horizontal(classes="button-row"):
                yield Button("Check All", id="check-all", variant="primary")
                yield Button("Clear All", id="clear-all")
                yield Button("Reset Generated Rules", id="reset-rules")
            with VerticalScroll(id="rules-list", classes="panel"):
                yield Static("No generated tags yet.", id="rules-preview")
            yield Static("Step 3: review and sort", classes="subheading")
            with Horizontal(classes="button-row"):
                yield Button("Back", id="back")
                yield Button("Review Sort", id="review", variant="success")
            yield Static("Ready.", id="status", classes="status")
            yield Static("No scan results yet.", id="preview", classes="panel")
        yield Footer()

    def _validate_source(self) -> tuple[Path, set[str]] | None:
        source_raw = self.query_one("#source", Input).value.strip()
        if not source_raw:
            self.set_status("Enter the source mbox path.")
            return None

        source = resolve_path(source_raw)
        if not source.exists():
            self.set_status("Source mbox file does not exist.")
            return None

        excluded_tags = parse_excluded_tags(self.query_one("#excluded", TextArea).text)
        self.session.values["sort_source"] = self.query_one("#source", Input).value
        self.session.values["sort_excluded"] = self.query_one("#excluded", TextArea).text
        self.session.values["sort_auto_output"] = self.query_one("#auto_output", Input).value
        return source, excluded_tags

    def _default_auto_output_dir(self, source: Path) -> Path:
        return source.parent / f"{source.stem}_sorted"

    def _resolve_auto_output_dir(self, source: Path) -> Path:
        raw_value = self.query_one("#auto_output", Input).value.strip()
        if raw_value:
            return resolve_path(raw_value)

        default_dir = self._default_auto_output_dir(source)
        self.query_one("#auto_output", Input).value = str(default_dir)
        self.session.values["sort_auto_output"] = str(default_dir)
        return default_dir

    def _current_config(self, source: Path, excluded_tags: set[str]) -> SortConfig:
        return SortConfig(
            source=source,
            rules=self._selected_rules(),
            excluded_tags=excluded_tags,
            existing_policy=self.existing_policy,
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        if event.button.id == "auto-generate":
            self._auto_generate_rules()
            return
        if event.button.id.startswith("move-up-"):
            self._move_rule(int(event.button.id.removeprefix("move-up-")), -1)
            return
        if event.button.id.startswith("move-down-"):
            self._move_rule(int(event.button.id.removeprefix("move-down-")), 1)
            return
        if event.button.id == "check-all":
            self._set_all_rule_checkboxes(True)
            self.set_status("Selected all generated rules.")
            return
        if event.button.id == "clear-all":
            self._set_all_rule_checkboxes(False)
            self.set_status("Cleared all generated rules.")
            return
        if event.button.id == "reset-rules":
            self.rules.clear()
            self.rule_enabled.clear()
            self._render_rule_checkboxes()
            self.set_status("Cleared the generated rules. Scan again to rebuild them.")
            return

        validated = self._validate_source()
        if validated is None:
            return
        source, excluded_tags = validated

        if event.button.id == "review":
            if self.scan_summary is None or self.scan_summary.source != source:
                self.set_status("Scan the source mbox first so the tags can be generated.")
                return
            if not self.rules:
                self.set_status("Generate rules first.")
                return

            selected_rules = self._selected_rules()
            if not selected_rules:
                self.set_status("Check at least one generated tag before reviewing the sort.")
                return

            existing_targets = [rule.target for rule in selected_rules if rule.target.exists()]
            if existing_targets:
                self.app.push_screen(
                    ExistingTargetPolicyScreen(existing_targets),
                    lambda choice: self._after_existing_policy(choice, source, excluded_tags),
                )
            else:
                self.existing_policy = "append"
                self._open_sort_review(source, excluded_tags)

    def _auto_generate_rules(self) -> None:
        validated = self._validate_source()
        if validated is None:
            return

        source, excluded_tags = validated
        output_dir = self._resolve_auto_output_dir(source)
        self.run_background(
            "Scanning tags and building rules...",
            lambda: scan_mbox(source),
            lambda summary: self._scan_and_generate_complete(summary, output_dir, excluded_tags),
        )

    def _scan_and_generate_complete(self, summary: ScanSummary, output_dir: Path, excluded_tags: set[str]) -> None:
        self.scan_summary = summary
        self.set_preview(format_scan_summary(summary))
        generated_rules = auto_generate_rules(summary, output_dir, excluded_tags)
        if not generated_rules:
            self.set_status("No non-excluded tags were available to generate rules.")
            return

        self.rules = generated_rules
        self.rule_enabled = [True] * len(self.rules)
        self._render_rule_checkboxes()
        self.set_status(f"Scanned tags and generated {len(self.rules)} tag rule(s) under {output_dir}.")

    def _render_rule_checkboxes(self) -> None:
        rules_list = self.query_one("#rules-list", VerticalScroll)
        rules_list.remove_children()

        if not self.rules:
            rules_list.mount(Static("No generated tags yet.", id="rules-preview"))
            return

        for index, rule in enumerate(self.rules, start=1):
            with_tag = ", ".join(rule.display_tags)
            row = Horizontal(classes="rule-row")
            rules_list.mount(row)
            row.mount(
                Checkbox(
                    f"{index}. {with_tag}",
                    value=self.rule_enabled[index - 1],
                    id=f"rule-check-{index - 1}",
                )
            )
            row.mount(Button("Up", id=f"move-up-{index - 1}"))
            row.mount(Button("Down", id=f"move-down-{index - 1}"))
            row.mount(Static(f"Target file: {rule.target}", classes="rule-target"))

    def _selected_rules(self) -> list[SortRule]:
        return [rule for rule, enabled in zip(self.rules, self.rule_enabled, strict=False) if enabled]

    def _set_all_rule_checkboxes(self, value: bool) -> None:
        self.rule_enabled = [value] * len(self.rules)
        self._render_rule_checkboxes()

    def _move_rule(self, index: int, direction: int) -> None:
        target_index = index + direction
        if index < 0 or index >= len(self.rules) or target_index < 0 or target_index >= len(self.rules):
            return

        self.rules[index], self.rules[target_index] = self.rules[target_index], self.rules[index]
        self.rule_enabled[index], self.rule_enabled[target_index] = self.rule_enabled[target_index], self.rule_enabled[index]
        self._render_rule_checkboxes()
        self.set_status(f"Moved rule {index + 1} {'up' if direction < 0 else 'down'}.")

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if not event.checkbox.id or not event.checkbox.id.startswith("rule-check-"):
            return

        index = int(event.checkbox.id.removeprefix("rule-check-"))
        if 0 <= index < len(self.rule_enabled):
            self.rule_enabled[index] = event.value

    def _after_existing_policy(self, choice: str | None, source: Path, excluded_tags: set[str]) -> None:
        if choice is None:
            self.set_status("Sort cancelled.")
            return
        self.existing_policy = choice
        self._open_sort_review(source, excluded_tags)

    def _open_sort_review(self, source: Path, excluded_tags: set[str]) -> None:
        config = self._current_config(source, excluded_tags)
        self.app.push_screen(
            ConfirmScreen("Review Sort", format_sort_review(self.scan_summary, config)),  # type: ignore[arg-type]
            lambda confirmed: self._confirm_sort(confirmed, config),
        )

    def _confirm_sort(self, confirmed: bool, config: SortConfig) -> None:
        if not confirmed:
            self.set_status("Sort cancelled.")
            return

        self.run_background(
            "Sorting messages into output mbox files...",
            lambda: sort_mbox_by_rules(config),
            lambda result: self.set_preview(format_sort_result(result)),
        )


class MoveScreen(BusyScreen):
    def compose(self):
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            yield Static("Move .eml by Delivered-To", classes="screen-title")
            yield Static(
                "Keep the original Delivered-To filter, now with the same review-and-run flow as the new mbox tools.",
                classes="screen-copy",
            )
            yield Input(value=self.session.values.get("move_source", ""), placeholder="Folder containing .eml files", id="source")
            yield Input(value=self.session.values.get("move_destination", ""), placeholder="Destination folder", id="destination")
            yield Input(value=self.session.values.get("move_domain", ""), placeholder="Domain to match, such as example.com", id="domain")
            yield Input(value=self.session.values.get("move_pattern", ""), placeholder="Optional custom regex", id="pattern")
            yield Checkbox("Recurse into subfolders", value=self.session.values.get("move_recursive", "true") == "true", id="recursive")
            yield Checkbox("Dry run only", value=self.session.values.get("move_dry_run", "true") == "true", id="dry_run")
            with Horizontal(classes="button-row"):
                yield Button("Back", id="back")
                yield Button("Review Move", id="review", variant="success")
            yield Static("Ready.", id="status", classes="status")
            yield Static("Waiting for review.", id="preview", classes="panel")
        yield Footer()

    def _validate_inputs(self) -> MoveConfig | None:
        source_raw = self.query_one("#source", Input).value.strip()
        destination_raw = self.query_one("#destination", Input).value.strip()
        domain = self.query_one("#domain", Input).value.strip()
        pattern = self.query_one("#pattern", Input).value.strip() or None

        if not source_raw or not destination_raw or not domain:
            self.set_status("Enter the source folder, destination folder, and domain.")
            return None

        source = resolve_path(source_raw)
        destination = resolve_path(destination_raw)
        if not source.exists():
            self.set_status("Source folder does not exist.")
            return None

        recursive = self.query_one("#recursive", Checkbox).value
        dry_run = self.query_one("#dry_run", Checkbox).value
        self.session.values["move_source"] = self.query_one("#source", Input).value
        self.session.values["move_destination"] = self.query_one("#destination", Input).value
        self.session.values["move_domain"] = domain
        self.session.values["move_pattern"] = self.query_one("#pattern", Input).value
        self.session.values["move_recursive"] = "true" if recursive else "false"
        self.session.values["move_dry_run"] = "true" if dry_run else "false"

        return MoveConfig(
            source=source,
            destination=destination,
            domain=domain,
            recursive=recursive,
            dry_run=dry_run,
            pattern=pattern,
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        config = self._validate_inputs()
        if config is None:
            return

        self.app.push_screen(
            ConfirmScreen(
                "Review Move",
                format_move_review(
                    config.source,
                    config.destination,
                    config.domain,
                    config.recursive,
                    config.dry_run,
                    config.pattern,
                ),
            ),
            lambda confirmed: self._confirm_move(confirmed, config),
        )

    def _confirm_move(self, confirmed: bool, config: MoveConfig) -> None:
        if not confirmed:
            self.set_status("Move cancelled.")
            return

        self.run_background(
            "Scanning .eml files...",
            lambda: move_eml_by_delivered_to(config),
            lambda result: self.set_preview(format_move_result(result)),
        )
