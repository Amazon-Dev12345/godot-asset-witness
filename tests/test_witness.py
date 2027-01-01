"""Regression tests for the resource inventory, log parser and CLI."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import witness


class WitnessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = self.write("run.log", "Loading resource: res://hero.gd\n")
        self.paths = self.write("paths.txt", "hero.gd\nunused.tres\n")

    def write(self, name, content=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def cli(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = witness.main(list(map(str, args)))
        self.assertEqual(code, expected, err.getvalue())
        if expected:
            self.assertTrue(err.getvalue().startswith("witness: "))
            self.assertEqual(out.getvalue(), "")
        else:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    def test_candidate_normalization(self):
        source = self.write("list", "\ufeff # header\n\n z\\Ã¥ b.png \nres://z/Ã¥ b.png\na.gd")
        self.assertEqual(witness.read_candidates(source), ["res://a.gd", "res://z/Ã¥ b.png"])

    def test_invalid_candidates_include_line_number(self):
        for name in ("../x", "res://", "/x", "a//b", "./x", "user://x", "C:\\x"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "list:3:"):
                witness.read_candidates(self.write("list", "# comment\nvalid.gd\n" + name))

    def test_powershell_candidate_list_and_mixed_log_encodings(self):
        path = "res://sprites/Å hero.png"
        self.paths.write_text(path + "\n", encoding="utf-16")
        message = f"Loading resource: {path}\r\n"
        self.log.write_bytes((message * 2).encode("utf-16"))
        other = self.write("other.log", message)
        big_endian = self.root / "other-be.log"
        big_endian.write_bytes(("\ufeff" + message).encode("utf-16-be"))
        result = witness.analyze(witness.read_candidates(self.paths), [self.log, other, big_endian])
        self.assertEqual(result["assets"], [
            {"path": path, "counts": [2, 1, 1], "status": "load attempted"}
        ])

    def test_invalid_encodings_cannot_silently_hide_attempts(self):
        for content in [b"bad\xffbytes", "Loading resource: res://hero.gd\n".encode("utf-16-le")]:
            self.log.write_bytes(content)
            with self.subTest(content=content), self.assertRaisesRegex(ValueError, "run.log: .*UTF-8"):
                witness.analyze(["res://hero.gd"], [self.log])
            self.cli("--candidates", self.paths, self.log, expected=2)

    def test_ansi_prefix_unicode_and_run_order(self):
        path = "res://sprites/Ã… hero.png"
        other = self.write("other.log", f"\ufeff[DEBUG] \x1b[32mLoading resource:\x1b[0m {path}\n"
                           f"Loading resource: \x1b[1;34m{path}\x1b[0m\n")
        result = witness.analyze([path, path, "res://hero.gd", "res://unused.gd"], [other, self.log])
        self.assertEqual(result["runs"], [str(other), str(self.log)])
        self.assertEqual(result["assets"], [
            {"path": "res://hero.gd", "counts": [0, 1], "status": "load attempted"},
            {"path": path, "counts": [2, 0], "status": "load attempted"},
            {"path": "res://unused.gd", "counts": [0, 0], "status": "unobserved"},
        ])
        self.assertEqual(result["summary"], {"candidates": 3, "attempted": 2, "unobserved": 1})

    def test_only_log_prefixes_can_precede_loads(self):
        log = self.write("prefixes", """Tutorial: Next line should say Loading resource: res://hero.gd
[DEBUG] Chat: Loading resource: res://hero.gd
[12:34:56.123] [DEBUG] Loading resource: res://hero.gd
0:00:02:013 Loading resource: res://hero.gd
""")
        self.assertEqual(witness.analyze(["res://hero.gd"], [log])["assets"][0]["counts"], [2])

    def test_ambiguous_lines_are_not_exact_attempts(self):
        log = self.write("noise", """NotLoading resource: res://hero.gd
Failed to load res://hero.gd
Loading resource: user://hero.gd
Loading resource: res://Hero.gd
Loading resource: res://hero.gd.remap
Loading resource: res://hero.gd (cached)
Loading resource: res://hero.gd Loading resource: res://hero.gd
""")
        self.assertEqual(witness.analyze(["res://hero.gd"], [log])["assets"][0]["counts"], [0])

    def test_project_inventory(self):
        project = self.write("game/project.godot").parent
        for name in ("hero.gd", "art/B.PNG", "art/B.PNG.import", "custom.xyz",
                     "custom.xyz.import", "orphan.import", "notes.txt", ".hidden.gd",
                     ".godot/imported/x.ctex", "skip/.gdignore", "skip/x.gd", "skip/sub/y.gd"):
            self.write("game/" + name)
        self.assertEqual(witness.scan_project(project),
                         ["res://art/B.PNG", "res://custom.xyz", "res://hero.gd"])

    def test_terminal_and_missing_inputs(self):
        out = self.cli("--candidates", self.paths, self.log)
        self.assertIn("2 candidates | 1 load attempted | 1 unobserved", out)
        self.assertIn("Unobserved does not mean safe to delete", out)
        self.cli("--project", self.root, self.log, expected=2)
        self.cli("--candidates", self.paths, self.root / "missing", expected=2)

    def test_project_reports(self):
        project = self.write("game/project.godot").parent
        self.write("game/hero.gd")
        data, page = self.root / "report.json", self.root / "report.html"
        self.assertEqual(self.cli("--project", project, self.log, "--json", data, "--html", page), "")
        self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["summary"]["attempted"], 1)
        self.assertIn("res://hero.gd", page.read_text(encoding="utf-8"))

    def test_output_conflicts_checked_before_writes(self):
        args = ("--candidates", self.paths, self.log)
        new = self.root / "new"
        for target in (self.log, self.paths, self.root, new):
            with self.subTest(target=target):
                self.cli(*args, "--json", new, "--html", target, expected=2)
                self.assertFalse(new.exists())
        self.assertEqual(self.log.read_text(), "Loading resource: res://hero.gd\n")
        self.assertEqual(self.paths.read_text(), "hero.gd\nunused.tres\n")

    def test_project_files_protected(self):
        for name in ("project.godot", "hero.gd", "hero.png.import"):
            with self.subTest(name=name):
                target = self.write("game/" + name, "original")
                self.cli("--project", target.parent, self.log, "--json", target, expected=2)
                self.assertEqual(target.read_text(), "original")

    def test_hard_link_to_input(self):
        alias = self.root / "alias"
        try:
            os.link(self.log, alias)
        except OSError as error:
            self.skipTest(str(error))
        self.cli("--candidates", self.paths, self.log, "--json", alias, expected=2)
        self.assertEqual(self.log.read_text(), "Loading resource: res://hero.gd\n")


if __name__ == "__main__":
    unittest.main()
