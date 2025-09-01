#!/usr/bin/env python3
import argparse
import os
import re
import shutil
import sys
from email import policy
from email.parser import BytesParser

try:
    # prompt_toolkit provides simple dialog helpers we can reuse for a lightweight TUI
    from prompt_toolkit.shortcuts import input_dialog, yes_no_dialog, message_dialog
    # ProgressBar appears in the same shortcuts module
    from prompt_toolkit.shortcuts import ProgressBar
except Exception:
    input_dialog = None  # type: ignore
    yes_no_dialog = None  # type: ignore
    message_dialog = None  # type: ignore
    ProgressBar = None  # type: ignore


def iter_eml_files(root: str, recursive: bool):
    if recursive:
        for dirpath, _, filenames in os.walk(root):
            for fn in filenames:
                if fn.lower().endswith(".eml"):
                    yield os.path.join(dirpath, fn)
    else:
        for fn in os.listdir(root):
            if fn.lower().endswith(".eml"):
                yield os.path.join(root, fn)


def delivered_to_matches(headers: list[str], domain: str, custom_pattern: str | None = None) -> bool:
    # Build a case-insensitive regex that matches any email at the specified domain.
    pattern = re.compile(custom_pattern, re.IGNORECASE) if custom_pattern else re.compile(
        r"\b[a-z0-9._%+-]+@" + re.escape(domain) + r"\b", re.IGNORECASE
    )
    for h in headers:
        if h and pattern.search(h):
            return True
    return False


def process_eml_files(source: str, dest: str, domain: str, recursive: bool, dry_run: bool, pattern: str | None, show_progress: bool = False):
    os.makedirs(dest, exist_ok=True)
    moved = 0
    scanned = 0

    files = list(iter_eml_files(source, recursive))

    def _process_path(path: str):
        nonlocal moved, scanned
        scanned += 1
        try:
            with open(path, "rb") as f:
                msg = BytesParser(policy=policy.default).parse(f)

            delivered_headers = msg.get_all("Delivered-To", [])

            if delivered_to_matches(delivered_headers or [], domain, pattern):
                rel_name = os.path.basename(path)
                target = os.path.join(dest, rel_name)

                if dry_run:
                    print(f"[DRY-RUN] Would move: {path} -> {target}")
                else:
                    shutil.move(path, target)
                    print(f"[MOVED] {path} -> {target}")
                moved += 1
            else:
                sample = "; ".join(delivered_headers or ["<none>"])
                print(f"[SKIPPED] {path} (Delivered-To: {sample})")

        except Exception as e:
            print(f"[ERROR] {path}: {e}")

    if show_progress and ProgressBar is not None:
        # Use prompt_toolkit's progress bar which nicely integrates with the TUI
        with ProgressBar(title="Processing .eml files") as pb:
            for path in pb(files):
                _process_path(path)
    else:
        for path in files:
            _process_path(path)

    print(f"\nDone. Scanned: {scanned} | Moved: {moved} | Kept: {scanned - moved}")


def run_tui():
    if input_dialog is None:
        print("prompt_toolkit is not installed. Run with CLI flags or install dependencies from requirements.txt.")
        return

    source = input_dialog(title="Source folder", text="Path to folder containing .eml files:").run()
    if not source:
        return

    destination = input_dialog(title="Destination folder", text="Folder to move matching .eml files into:").run()
    if not destination:
        return

    domain = input_dialog(title="Domain", text="Domain to match (e.g., example.com):").run()
    if not domain:
        return

    pattern = input_dialog(title="Optional regex", text="Optional custom regex (leave blank to use domain):").run()
    if pattern == "":
        pattern = None

    recursive = yes_no_dialog(title="Recursive?", text="Recurse into subfolders?").run()
    dry_run = yes_no_dialog(title="Dry run?", text="Show what would be moved without changing files?").run()

    message_dialog(title="Starting", text="Processing will start and a progress bar will be shown in the TUI.").run()

    # Run the main work. Output goes to stdout so the user sees it in the terminal.
    process_eml_files(source=source, dest=destination, domain=domain, recursive=recursive, dry_run=dry_run, pattern=pattern, show_progress=(ProgressBar is not None))


def main():
    # If any args are provided, behave like the original CLI. If none, start the TUI.
    if len(sys.argv) == 1:
        run_tui()
        return

    parser = argparse.ArgumentParser(
        description="Move .eml files if ANY Delivered-To header matches a domain (via regex)."
    )
    parser.add_argument("-s", "--source", required=True, help="Path to folder containing .eml files")
    parser.add_argument("-o", "--destination", required=True, help="Folder to move matching .eml files into")
    parser.add_argument("-D", "--domain", required=True, help="Domain to match (e.g., example.com)")
    parser.add_argument("-r", "--recursive", action="store_true", help="Recurse into subfolders")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be moved without changing files")
    parser.add_argument(
        "-p", "--pattern",
        help=("Optional custom regex to use instead of the default domain matcher. "
              "Example: '(?i)\\b[a-z0-9._%+-]+@(?:sub\\.)?example\\.com\\b'")
    )
    parser.add_argument("--progress", action="store_true", help="Show a live progress bar (TUI only) or force progress in CLI when available")

    args = parser.parse_args()
    process_eml_files(
        source=args.source,
        dest=args.destination,
        domain=args.domain,
    recursive=args.recursive,
    dry_run=args.dry_run,
    pattern=args.pattern,
    show_progress=args.progress and ProgressBar is not None,
    )


if __name__ == "__main__":
    main()
