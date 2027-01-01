# Godot Asset Witness

Compare Godot playtests to see which resources the engine tried to load in each run. Give Witness a project or a shortlist of paths and one or more verbose logs. Use the report to spot gaps in playtest coverage, including assets selected by code at runtime.

![Example report](docs/preview.png)

PowerShell logs and candidate lists can use UTF-8 or UTF-16 with a byte order mark. Save unmarked UTF-16 files again with a BOM before importing.

## Windows app

[Download the Windows x64 ZIP](https://github.com/Amazon-Dev12345/godot-asset-witness/releases/latest/download/godot-asset-witness-windows-x64.zip), extract the whole folder and open `godot-asset-witness.exe`. No Python installation is needed. Select **Load example** or browse to your own files. Choose a destination and select **Create report** to open a new local report in your browser. The app creates a fresh folder each time. Use a TXT candidate list in the Windows app or use the command line for a project-wide scan.

The Windows builds are unsigned. To build from a clean Git checkout on x64 Windows, install the project's Python dependencies and PyInstaller 6. Run `python build_windows.py` to produce the portable folder and ZIP in `dist/`.

## Try it in 30 seconds

From the repository root, run this with Python 3.11 or newer. The bundled log excerpts from the demo need no Godot installation or Python packages.

```sh
python witness.py --candidates examples/candidates.txt examples/red.log examples/blue.log --html report.html
```

Open `report.html` in a browser. Red appears only in the first run and blue only in the second. Filter by **unobserved** to find gold. The demo can load gold, but neither playtest selected it.

## Replay the demo

With Godot 4 on your PATH, capture a fresh run in a new log file.

```sh
godot --headless --verbose --path examples/demo --script play.gd -- red > red-run.log 2>&1
python witness.py --candidates examples/candidates.txt red-run.log
```

In Windows PowerShell 5.1, replace `> red-run.log 2>&1` with `2>&1 | Out-File -Encoding utf8 red-run.log` to ensure UTF-8 output.

Change `red` to `gold` and the filename to `gold-run.log`. Pass both logs to Witness to compare the runs. Use UTF-8 or BOM-marked UTF-16.

## Check your project

Run your game with `--verbose` and save a separate log for each playtest. Choose fresh output filenames outside the project. Existing reports there can be overwritten.

```sh
python witness.py --project ./game tutorial.log boss.log --html coverage.html --json coverage.json
```

- `--project` scans the directory containing `project.godot` for known resource extensions and files with an `.import` sidecar. It skips dotfiles, hidden directories beginning with a dot, symlinks and directories marked with `.gdignore`.
- `--candidates` takes one project-relative path per line, with or without `res://`. Blank lines and lines starting with `#` are ignored.
- Omit both output flags for a terminal table. Counts follow the order of the log arguments.

## What the counts mean

Each matching `Loading resource: res://...` line counts as one attempt. Matching is exact and case-sensitive. Repeated attempts count separately. A load can fail, and a cached resource may be reused without another log entry.

**Unobserved means no matching line appeared in the supplied logs.** Check other routes, log settings and path differences before drawing conclusions. A zero count cannot establish that an asset is safe to delete.

## Tests

```sh
python -m unittest discover -s tests
```

[MIT License](LICENSE)
