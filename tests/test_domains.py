import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from build import ROOT, read_category


class TestDomains(unittest.TestCase):
    def test_all_formats(self):
        sources = list((ROOT / "domains").glob("*/*.json"))
        names = {path.stem for path in sources}
        for ext, folder in [("json", "sing-box"), ("srs", "sing-box"), ("list", "shadowrocket")]:
            self.assertEqual(names, {p.stem for p in (ROOT / folder).glob("*." + ext)})
        with tempfile.TemporaryDirectory() as directory:
            decoded = Path(directory) / "decoded.json"
            for path in sources:
                with self.subTest(category=path.stem):
                    binary = ROOT / "sing-box" / (path.stem + ".srs")
                    subprocess.run(["sing-box", "rule-set", "decompile", str(binary), "-o", str(decoded)], check=True)
                    expected = read_category(path)
                    self.assertEqual(json.loads(binary.with_suffix(".json").read_text())["rules"], [expected])
                    actual = json.loads(decoded.read_text())["rules"]
                    for kind, values in expected.items():
                        self.assertEqual(set(values), {v for rule in actual for v in ([rule[kind]] if isinstance(rule.get(kind), str) else rule.get(kind, []))})
                    listing = ROOT / "shadowrocket" / (path.stem + ".list")
                    expected_lines = ["DOMAIN," + d for d in expected.get("domain", [])]
                    expected_lines += ["DOMAIN-SUFFIX," + d for d in expected.get("domain_suffix", [])]
                    self.assertCountEqual(listing.read_text().splitlines(), expected_lines)

    def test_reject_invalid_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            for entry in ["", "127.0.0.1", "https://example.com", "example.com,A", "x.local", "a@b.org", "example.com\nexample.com"]:
                path.write_text(json.dumps({"domain": entry.splitlines()}))
                with self.assertRaises(ValueError):
                    read_category(path)
