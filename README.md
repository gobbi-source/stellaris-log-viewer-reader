# Stellaris Log Viewer

Thank you very much if you want to contribute! Feel free to open issues and request changes: I will get back to you within 30 days, family permitting.

A graphical (PyQt6) viewer for the Stellaris `error.log`, made for people who use or develop mods.

## Features
- Filters by category, split into **Errors** and **Warnings**, with counts.
- A notice when a file is not parsed correctly (`Expected format is "key={"`) or a component is unknown.
- **Cascade** column: probable cause, nearby errors and consequences (which can be hidden).
- Text search, full message details, drag and drop, reload.
- Italian and English interface: it follows the system language (English for any other language) and can be changed from the drop-down list.
- Unhandled Python errors are written to `stellaris_log_viewer.log`, in the program folder.

## Installation
Python 3.9 or later is required.

```bash
git clone <repository-URL>
cd stellaris-log-viewer
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage
```bash
python stellaris_log_viewer.py                      # then click "Open…"
python stellaris_log_viewer.py path/to/error.log
```

Keep `translations.json` in the same folder as the script.

Usual location of the game log:

| System | Path |
|---|---|
| Windows | `Documents\Paradox Interactive\Stellaris\logs\error.log` |
| Linux | `~/.local/share/Paradox Interactive/Stellaris/logs/error.log` |
| macOS | `~/Documents/Paradox Interactive/Stellaris/logs/error.log` |

## Limitations
Cascade detection is a heuristic: it looks for lost keys and for errors within 40 lines of the break. Always check the file it points to.

## Contributing
Issues and merge requests are welcome. If an error is classified incorrectly, attach the log lines (without paths or personal data).

- To add a category, add a line to `RULES` (the first matching rule wins) and a `cat_<id>` entry for each language in `translations.json`.
- To add a language, add a new block to `translations.json` with the same keys as `en`.

## License
[GPL-3.0-or-later](LICENSE).

This is a hobby project, not affiliated with Paradox Interactive. Stellaris is a trademark of Paradox Interactive AB.