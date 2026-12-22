"""Distribution and isolation tests using generated, non-client data."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from form_sample import package, para
from persiandeid import __version__
from persiandeid.bench.evaluation import evaluate, load_index, find_files
from persiandeid.core import runtime_info
from persiandeid.studio.session import ROOT, models_path
from tools.check_index import allowed

REPO = Path(__file__).resolve().parents[1]


class Distribution(unittest.TestCase):
    def test_version_and_assets(self):
        self.assertIn(f'version = "{__version__}"', (REPO / "pyproject.toml").read_text("utf8"))
        citation = (REPO / "CITATION.cff").read_text("utf8")
        self.assertIn(__version__, citation)
        version = next(line.split('"')[1] for line in citation.splitlines() if line.startswith("version: "))
        self.assertIn(f'/releases/tag/v{version}"', citation)
        engine, build = version.split("-rc.", 1)
        self.assertEqual(__version__, engine + "rc" + build.split(".")[0])
        checksums = (REPO / "installer/desktop/SHA256SUMS.txt").read_text("ascii")
        self.assertIn(f"PersianDeID-AI-RC{build}-Desktop-x64.exe", checksums)
        self.assertIn("PersianDeID Studio", (ROOT / "studio.html").read_text("utf8"))
        self.assertTrue((ROOT / "assets/persiandeid.svg").is_file())

    def test_source_launcher(self):
        command = (REPO / "PersianDeID.cmd").read_text("ascii")
        self.assertIn("-m persiandeid", command)
        self.assertNotIn("USERPROFILE", command)
        self.assertFalse(any((REPO / "persiandeid").rglob("corpus_index.json")))

    def test_external_manifest_is_opt_in(self):
        with TemporaryDirectory() as t, patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PERSIANDEID_BENCH_INDEX", None)
            root = Path(t).resolve()
            collection = root / "05 - مجموعه ساختگی"
            collection.mkdir()
            (collection / "item.docx").write_bytes(package(para("ماده ۲۱۹")))
            self.assertEqual(list(find_files(root)), [])
            index = root / "external.json"
            index.write_text(json.dumps({
                "categories": {"C005": sha256(collection.name.encode()).hexdigest()},
                "representatives": ["C005-D0001"], "reserved": []}), encoding="utf-8")
            os.environ["PERSIANDEID_BENCH_INDEX"] = str(index)
            report = evaluate(root, "representative")
            self.assertEqual(report["selected"], 1)
            self.assertFalse(report["accuracy_measured"])
            self.assertNotIn(collection.name, json.dumps(report, ensure_ascii=False))
            self.assertNotIn("item.docx", json.dumps(report))

    def test_invalid_manifest_fails_closed(self):
        with TemporaryDirectory() as t, patch.dict(os.environ):
            p = Path(t).resolve() / "metadata.json"
            os.environ["PERSIANDEID_BENCH_INDEX"] = str(p)
            for bad in ({"categories": {}}, {"categories": {"C001": "x"}},
                        {"categories": {"C001": "a"*64}, "reserved": ["1"], "representatives": []}):
                p.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    load_index()

    def test_staged_input_denied(self):
        for path in ("app/corpus_index.json", "docs/labels.json", "tests/synthetic/another.json",
                     "examples/client.docx", "models/peyma/pytorch_model.bin", ".env", "archive/a.txt"):
            self.assertFalse(allowed(path, b"{}", {}))
        self.assertFalse(allowed("README.md", b"gh" + b"p_" + b"q"*36, {}))
        self.assertFalse(allowed("README.md", b"C:" + b"/Use" + b"rs/test", {}))

    def test_fixture_hash_is_enforced(self):
        path = "tests/expected.json"
        data = (REPO / path).read_bytes()
        approved = {path: sha256(data).hexdigest()}
        self.assertTrue(allowed(path, data, approved))
        self.assertFalse(allowed(path, data+b" ", approved))

    def test_model_location_and_compatibility(self):
        with TemporaryDirectory() as t, patch.dict(os.environ):
            root = Path(t)
            os.environ["PERSIANDEID_MODELS"] = str(root)
            self.assertEqual(models_path(), root)
            old = root / "ghost_model_revision.json"
            old.write_text("{}")
            self.assertEqual(runtime_info.revision_file(root), old)
            new = root / "persiandeid_model_revision.json"
            new.write_text("{}")
            self.assertEqual(runtime_info.revision_file(root), new)

    def test_source_models_default(self):
        with patch.dict(os.environ):
            os.environ.pop("PERSIANDEID_MODELS", None)
            self.assertEqual(models_path(), REPO / "models")
