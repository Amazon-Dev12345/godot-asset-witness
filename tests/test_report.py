"""Regression tests for the standalone HTML report."""

import unittest
from html import escape
from html.parser import HTMLParser

from report import render


class ReportReader(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.rows = []
        self.metrics = []
        self.sources = []
        self.cell = None
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "script" and "src" in dict(attrs):
            self.sources.append(dict(attrs)["src"])
        if tag == "tr":
            self.rows.append([])
        if tag in ("th", "td", "dt", "dd"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td", "dt", "dd"):
            target = self.metrics if tag in ("dt", "dd") else self.rows[-1]
            target.append("".join(self.cell).strip())
            self.cell = None


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "summary": {"candidates": 3, "attempted": 2, "unobserved": 1},
            "runs": ["first.log", "second.log"],
            "assets": [
                {"path": "hero.gd", "status": "load attempted", "counts": [12, 3]},
                {"path": "map.tscn", "status": "load attempted", "counts": [0, 5]},
                {"path": "tree.png", "status": "unobserved", "counts": [0, 0]},
            ],
        }

    def test_summary_and_counts_by_run(self):
        report = ReportReader(render(self.data))
        self.assertEqual(report.metrics, [
            "Candidates", "3", "Load attempted", "2", "Unobserved", "1",
        ])
        self.assertEqual(report.rows, [
            ["Asset path", "Status", "Run 1", "Run 2"],
            ["hero.gd", "load attempted", "12", "3"],
            ["map.tscn", "load attempted", "0", "5"],
            ["tree.png", "unobserved", "0", "0"],
        ])

    def test_paths_are_escaped(self):
        run = 'logs/<script src="remote.js"></script>&.log'
        asset = "res://<b>O'Brien & Co</b>.gd"
        self.data["runs"][0] = run
        self.data["assets"][0]["path"] = asset
        page = render(self.data)
        for path in (run, asset):
            self.assertIn(escape(path), page)
            self.assertNotIn(path, page)
        self.assertEqual(ReportReader(page).rows[1][0], asset)

    def test_empty_report(self):
        page = render({
            "summary": {"candidates": 0, "attempted": 0, "unobserved": 0},
            "assets": [], "runs": [],
        })
        self.assertIn("No runs supplied", page)
        self.assertIn("No candidate assets found", page)
        self.assertEqual(ReportReader(page).rows, [["Asset path", "Status"]])

    def test_no_external_scripts(self):
        self.assertEqual(ReportReader(render(self.data)).sources, [])

    def test_limits_of_log_evidence_are_clear(self):
        page = render(self.data)
        self.assertIn("Unobserved does not mean safe to delete", page)
        self.assertIn("An attempt does not confirm a successful load", page)
