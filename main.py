#!/usr/bin/env python3
from __future__ import annotations

import sys


def main() -> int:
    try:
        from mbox_filter.app import MailToolkitApp
    except ImportError as exc:
        print(
            "Unable to start the terminal UI because a dependency is missing.\n"
            "Install the project requirements first with:\n"
            "  pip install -r requirements.txt\n"
            f"\nDetails: {exc}",
            file=sys.stderr,
        )
        return 1

    MailToolkitApp().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
