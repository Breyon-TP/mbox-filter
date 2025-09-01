# mbox-filter

mbox-filter is a small utility to move .eml files when their Delivered-To header matches a specified domain (or a custom regex). It supports a simple text-based TUI when run without arguments (if `prompt_toolkit` is installed) and a flexible CLI for scripting and automation.

## Features

- Scan a folder (optionally recursively) for `.eml` files
- Inspect `Delivered-To` headers and match against a domain or custom regex
- Move matching messages to a destination folder
- Dry-run mode to preview actions
- Optional TUI with progress bar when `prompt_toolkit` is available

## Requirements

- Python 3.8+
- Packages listed in `requirements.txt` (optional for TUI):

```powershell
prompt_toolkit>=3.0
pyinstaller
```

If you don't need the TUI, the script works with the Python standard library only.

## Installation

1. (optional) Create and activate a virtual environment:

```powershell
# from project root
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

2. Install dependencies (only needed for the TUI or building an exe):

```powershell
pip install -r requirements.txt
```

## Usage

There are two ways to run the tool:

- Interactive TUI (no args):

```powershell
python main.py
```

The TUI asks for source/destination folders, domain (or optional regex), whether to recurse, and whether to run a dry-run. A progress bar is shown when `prompt_toolkit` is installed.

- CLI mode (scriptable):

```powershell
python main.py -s C:\path\to\emls -o C:\path\to\out -D example.com --dry-run -r
```

Options:

- `-s, --source`    : Path to folder containing `.eml` files (required)
- `-o, --destination`: Folder to move matching `.eml` files into (required)
- `-D, --domain`    : Domain to match (e.g., `example.com`) (required)
- `-r, --recursive` : Recurse into subfolders
- `--dry-run`       : Show what would be moved without changing files
- `-p, --pattern`   : Optional custom regex (use this instead of the domain matcher)
- `--progress`      : Show a live progress bar when available

Regex example (case-insensitive local/secondary domain match):

```
# match user@example.com or user@sub.example.com
(?i)\b[a-z0-9._%+-]+@(?:[a-z0-9-]+\.)*example\.com\b
```

Notes on behavior:

- The script checks ALL `Delivered-To` headers and moves a file if any header matches.
- When `--dry-run` is used the script prints what it would move but does not modify files.
- Files are moved using `shutil.move`, preserving the filename. If a file with the same name exists in the destination, `shutil.move` will overwrite or raise depending on OS semantics.

## Building a single-file executable

You can create a single-file executable with PyInstaller (the `build/` folder in this repo shows an example build):

```powershell
pyinstaller --onefile .\main.py
```

After building, the executable will be in `dist\main.exe` (or similar). The project already includes a `build\` output from a previous run.

## Example run

Dry-run scanning a folder recursively for messages to `example.com`:

```powershell
python main.py -s C:\Users\You\MailArchive -o C:\Users\You\Moved -D example.com -r --dry-run
```

## Troubleshooting

- If the TUI doesn't start, install `prompt_toolkit` (`pip install prompt_toolkit`) or run with CLI flags.
- If PyInstaller fails, verify you have a supported Python version and that `pyinstaller` is installed in the active environment.
