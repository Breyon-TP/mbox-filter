from __future__ import annotations

from textual.app import App

from mbox_filter.models import SessionState
from mbox_filter.screens import HomeScreen


class MailToolkitApp(App[None]):
    CSS = """
    Screen {
        background: #10151d;
        color: #f5f7fb;
    }

    Header {
        background: #152232;
        color: #f5f7fb;
    }

    Footer {
        background: #152232;
        color: #dce7f5;
    }

    .screen-body {
        padding: 1 2;
    }

    .hero-title, .screen-title {
        content-align: center middle;
        text-style: bold;
        color: #8de0b7;
        margin: 1 0;
    }

    .hero-title {
        height: 3;
    }

    .hero-copy, .screen-copy {
        color: #dce7f5;
        margin: 0 0 1 0;
    }

    .subheading {
        margin: 1 0 0 0;
        color: #ffcf7a;
        text-style: bold;
    }

    Input, TextArea {
        margin: 0 0 1 0;
    }

    TextArea {
        height: 4;
    }

    .button-row, .menu-row, .dialog-buttons {
        height: auto;
        margin: 1 0;
    }

    Button {
        margin-right: 1;
    }

    .panel, .dialog-body {
        background: #152232;
        color: #f5f7fb;
        border: round #36506d;
        padding: 1;
        margin: 1 0;
    }

    .rule-row {
        height: auto;
        margin: 0 0 1 0;
    }

    .rule-target {
        color: #a8c3df;
        width: 1fr;
        margin: 0 0 0 1;
    }

    #rules-list {
        height: 12;
    }

    #rules-list Checkbox {
        width: 1fr;
    }

    .dialog-title {
        background: #1b324a;
        color: #8de0b7;
        text-style: bold;
        padding: 1;
        border: round #36506d;
    }

    .status {
        color: #ffcf7a;
        margin: 0 0 1 0;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.session = SessionState()

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())
