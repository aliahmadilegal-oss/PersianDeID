"""Small distribution checks using synthetic input only."""
from pathlib import Path
import subprocess
import sys
import unittest

from form_sample import package, row, table
from persiandeid.core.intake import ingest_bytes
from persiandeid.studio.print_word import html_view
from persiandeid.studio.studio_review import FIELDS, StudioReview

ROOT = Path(__file__).resolve().parents[1]


class SourcePreview(unittest.TestCase):
    def test_example_on_legacy_windows_stdout(self):
        # -E ignores PYTHONIOENCODING. Set the initial stream codec inside the child.
        code = (
            "import runpy, sys\n"
            "sys.stdout.reconfigure(encoding='cp1252', errors='strict')\n"
            "runpy.run_module('examples.review', run_name='__main__')"
        )
        result = subprocess.run(
            [sys.executable, "-B", "-E", "-S", "-c", code],
            cwd=ROOT, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8").splitlines(),
                         ["تلفن: (حذف شده)، ماده ۲۱۹ قانون مدنی"])

    def test_project_marker_in_rtl_print_source(self):
        title = "سازنده و مدیر عامل شرکت رز نو پروژه "
        project = "سپهر نگین"
        raw = package(table(row("سمت", title + project)))
        review = StudioReview(raw, ".docx", "no-ai")
        batch = review.configure({"fields": list(FIELDS)}, True)
        decisions = {"org": "KEEP", "project": "REMOVE"}
        choices = {i["id"]: decisions[i["kind"]] for i in review.items if i["action"] == "REVIEW"}
        draft = review.finish({**batch, "choices": choices})["draft"]
        expected = title + "(حذف شده)"
        self.assertEqual(draft.splitlines(), ["سمت", expected])
        self.assertEqual(ingest_bytes(review.word, ".docx")["blocks"][1]["raw_text"], expected)
        html = html_view(review.word)
        self.assertIn('<table dir="rtl">', html)
        self.assertIn('<p dir="rtl">' + expected + '</p>', html)
        self.assertNotIn(project, html)
