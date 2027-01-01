"""Compare Godot verbose resource load attempts across playtest logs."""

import argparse
import codecs
import io
import json
import os
import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TIMESTAMP = r"(?:\d{4}-\d{2}-\d{2}[ T])?\d+:\d{2}:\d{2}(?:[.,:]\d+)?Z?"
LOAD = re.compile(
    rf"^\s*(?:(?:\[{TIMESTAMP}\]|{TIMESTAMP}|\[DEBUG\])\s*)*"
    r"Loading resource:\s*(res://.+)"
)
EXTENSIONS = set("""
.anim .atlastex .bmp .csv .ctex .cur .dae .dds .exr .fbx .fontdata .gd
.gdextension .gdshader .gdshaderinc .glb .gltf .hdr .ico .jpeg .jpg .ktx
.material .mesh .mp3 .mtl .obj .ogv .ogg .otf .pck .png .po .res .scn
.shader .shape .svg .tga .theme .translation .tres .tscn .ttf .wav .webp
.woff .woff2
""".split())


def _read_lines(path):
    """Stream UTF-8 or BOM-marked UTF-16, including Windows PowerShell output."""
    with Path(path).open("rb") as stream:
        prefix = stream.peek(2)[:2]
        encoding = "utf-16" if prefix in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) else "utf-8-sig"
        with io.TextIOWrapper(stream, encoding=encoding) as source:
            try:
                for line in source:
                    # ASCII in unmarked UTF-16 also decodes as UTF-8 with NULs.
                    # It would otherwise look just like a log with no attempts.
                    if "\0" in line:
                        raise ValueError(f"{path}: unexpected NUL. Save as UTF-8 or UTF-16 with a BOM.")
                    yield line
            except UnicodeError as error:
                raise ValueError(f"{path}: save as UTF-8 or UTF-16 with a BOM.") from error


def read_candidates(path):
    paths = set()
    for number, line in enumerate(_read_lines(path), 1):
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        relative = name.removeprefix("res://").replace("\\", "/")
        if ":" in relative or any(p in {"", ".", ".."} for p in relative.split("/")):
            raise ValueError(f"{path}:{number}: invalid resource path {name!r}")
        paths.add("res://" + relative)
    return sorted(paths)


def _raise(error):
    raise error


def scan_project(path):
    root = Path(path)
    if not (root / "project.godot").is_file():
        raise ValueError(f"{root}: missing project.godot")
    paths = []
    for folder, dirs, files in os.walk(root, onerror=_raise):
        if ".gdignore" in files:
            dirs.clear()
            continue
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        names = set(files)
        for name in files:
            file = Path(folder) / name
            if name.startswith(".") or file.is_symlink():
                continue
            if file.suffix.lower() in EXTENSIONS or name + ".import" in names:
                paths.append("res://" + file.relative_to(root).as_posix())
    return sorted(paths)


def analyze(candidates, logs):
    runs = [str(log) for log in logs]
    counts = {name: [0] * len(runs) for name in sorted(set(candidates))}
    for index, log in enumerate(runs):
        for line in _read_lines(log):
            match = LOAD.search(ANSI.sub("", line))
            if match:
                name = match[1].rstrip()
                if name in counts:
                    counts[name][index] += 1
    assets = [
        {"path": name, "counts": values,
         "status": "load attempted" if any(values) else "unobserved"}
        for name, values in counts.items()
    ]
    attempted = sum(any(values) for values in counts.values())
    return {
        "runs": runs,
        "assets": assets,
        "summary": {"candidates": len(assets), "attempted": attempted,
                    "unobserved": len(assets) - attempted},
    }


def _check_outputs(outputs, inputs):
    protected = {path.resolve() for path in inputs}
    identities = {(s.st_dev, s.st_ino) for s in map(Path.stat, protected)}
    for path in outputs:
        resolved = path.resolve()
        if path.exists() and not path.is_file():
            raise ValueError(f"{path}: expected a regular output file")
        if path.exists():
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)
            if identity in identities:
                raise ValueError(f"{path}: output conflicts with an input or another output")
            identities.add(identity)
        if resolved in protected:
            raise ValueError(f"{path}: output conflicts with an input or another output")
        protected.add(resolved)


def _terminal(data):
    print("{candidates} candidates | {attempted} load attempted | "
          "{unobserved} unobserved".format(**data["summary"]))
    for index, run in enumerate(data["runs"], 1):
        print(f"Run {index}: {run}")
    for asset in data["assets"]:
        values = "  ".join(map(str, asset["counts"]))
        print(f"{asset['status']:14}  {values}  {asset['path']}")
    print("Counts show attempts in run order. Unobserved does not mean safe to delete.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--candidates", type=Path, help="UTF-8 list of project paths")
    source.add_argument("--project", type=Path, help="directory containing project.godot")
    parser.add_argument("logs", nargs="+", type=Path, help="verbose logs in run order")
    parser.add_argument("--json", type=Path, metavar="FILE")
    parser.add_argument("--html", type=Path, metavar="FILE")
    args = parser.parse_args(argv)
    try:
        inputs = list(args.logs)
        if args.project:
            candidates = scan_project(args.project)
            inputs.append(args.project / "project.godot")
            inputs.extend(args.project / name[6:] for name in candidates)
        else:
            candidates = read_candidates(args.candidates)
            inputs.append(args.candidates)
        outputs = [p for p in (args.json, args.html) if p]
        if outputs:
            for dest in outputs:
                if dest.is_symlink() or (args.project and dest.exists()
                                         and dest.resolve().is_relative_to(args.project.resolve())):
                    raise ValueError(f"{dest}: choose a new report or a location outside the project")
            _check_outputs(outputs, inputs)
        data = analyze(candidates, args.logs)
        if args.html:
            from report import render
            html = render(data)
        if args.json:
            args.json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        if args.html:
            args.html.write_text(html, encoding="utf-8")
        if not outputs:
            _terminal(data)
    except (OSError, ValueError, ImportError) as error:
        print(f"witness: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
