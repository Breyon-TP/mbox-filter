# mbox-filter

`mbox-filter` is now a small terminal mail toolkit launched from one main Python file. It provides a full-screen Textual UI with three workflows:

- Convert `.mbox` archives into `.eml` files organized into tag folders
- Sort `.mbox` messages into other `.mbox` files using tag rules
- Move `.eml` files whose `Delivered-To` headers match a domain or regex

## Features

- One launcher: `python main.py`
- Session-friendly TUI with separate screens, review steps, and result summaries
- Gmail-style tag detection from `X-Gmail-Labels`, with fallback support for `Keywords` and `X-Keywords`
- Default exclusion handling for junk tags such as `Spam` and `Trash`
- First-rule-wins routing for tag-based `.mbox` sorting
- Tag-based `.eml` export with safe unique filenames
- Existing Delivered-To `.eml` mover retained as a third tool
- Source `.mbox` processing is sequential and intended for very large archives, including multi-GB files

## Requirements

- Python 3.10+
- Packages in `requirements.txt`

```powershell
pyinstaller
textual>=0.58,<1.0
```

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Usage

Run the toolkit:

```powershell
python main.py
```

The home screen lets you choose between:

1. `Convert mbox to .eml`
2. `Sort mbox by tags`
3. `Move .eml by Delivered-To`

### Convert mbox to .eml

- Scans a source `.mbox`
- Shows discovered tags and counts
- Lets you edit excluded tags
- Exports messages into tag-named folders under the output directory
- Uses `untagged` when no remaining tag is available

### Sort mbox by tags

- Starts from the source `.mbox` path
- Scans the archive and auto-generates one output rule per discovered non-excluded tag
- Shows a checkbox beside each generated tag, with every tag selected by default
- Lets you uncheck any generated tag you do not want before the sort runs
- Lets you move tags up or down to control the final sort order
- Uses generated output files such as:

```text
C:\mail\Category Personal.mbox <= Category Personal
C:\mail\promotions.mbox <= Category Promotions
```

- Writes each message to at most one output `.mbox`
- Skips unmatched messages and reports them at the end
- Prompts for append vs replace when an output `.mbox` already exists

### Move .eml by Delivered-To

- Scans a folder of `.eml` files
- Matches against a domain or optional regex
- Supports recursive scanning and dry-run mode

## Tests

Run the unit tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Building an executable

```powershell
pyinstaller .\main.spec
```

The executable is written to `dist\`.

## Notes

- The `.mbox` workflows treat the source archive as read-only.
- Large `.mbox` files are processed in sequential streaming passes rather than being indexed or loaded entirely into memory.
- Very large archives can still take a long time because scanning and execution are separate passes, but memory use stays bounded to one message at a time plus small summary state.
- If the TUI does not start, install the requirements first and confirm that `textual` is available in the active environment.
