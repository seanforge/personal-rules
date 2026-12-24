import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from build import ROOT, GROUPS, collect, read_category


def matches(rule, host):
    return host in rule.get("domain", []) or any(
        host == d or host.endswith("." + d) for d in rule.get("domain_suffix", [])
    )


class TestDomains(unittest.TestCase):
    def test_outputs(self):
        bundles = collect(ROOT / "domains")
        names = {"bundle-" + g for g in GROUPS} | {"etsy"}
        for ext, folder in [("json", "sing-box"), ("srs", "sing-box"), ("list", "shadowrocket")]:
            self.assertEqual(names, {p.stem for p in (ROOT / folder).glob("*." + ext)})
        with tempfile.TemporaryDirectory() as directory:
            decoded = Path(directory) / "decoded.json"
            for name, expected in bundles["sing-box"].items():
                binary = ROOT / "sing-box" / (name + ".srs")
                subprocess.run(["sing-box", "rule-set", "decompile", str(binary), "-o", str(decoded)], check=True)
                self.assertEqual(json.loads(binary.with_suffix(".json").read_text())["rules"], [expected])
                actual = json.loads(decoded.read_text())["rules"]
                for kind in ("domain", "domain_suffix"):
                    values = [r.get(kind, []) for r in actual]
                    self.assertEqual(set(expected.get(kind, [])), {v for vs in values for v in ([vs] if isinstance(vs, str) else vs)})
        for name, rule in bundles["shadowrocket"].items():
            listing = ROOT / "shadowrocket" / (name + ".list")
            lines = ["DOMAIN," + d for d in rule.get("domain", [])]
            lines += ["DOMAIN-SUFFIX," + d for d in rule.get("domain_suffix", [])]
            self.assertCountEqual(listing.read_text().splitlines(), lines)

    def test_membership(self):
        for rules in collect(ROOT / "domains").values():
            for domain, second in [("etsy.com", "account-services"), ("etsystatic.com", "account-services"),
                                   ("openai.com", "content-delivery"), ("oaiusercontent.com", "content-delivery")]:
                for host in (domain, "sub." + domain):
                    self.assertEqual({g for g, r in rules.items() if g.startswith("bundle-") and matches(r, host)},
                                     {"bundle-high-volume", "bundle-" + second})
            self.assertFalse(matches(rules["bundle-high-volume"], "browser-intake-datadoghq.com"))
            self.assertTrue(matches(rules["bundle-platform-exceptions"], "browser-intake-datadoghq.com"))

    def test_discovery_formats_and_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "domains"
            shutil.copytree(ROOT / "domains", root)
            path = root / "new" / "sample.json"
            path.parent.mkdir()
            data = dict(groups=["regional-services"], formats=["shadowrocket"], domain=["sub.example.org"])
            path.write_text(json.dumps(data))
            sets = collect(root)
            for fmt, groups in sets.items():
                self.assertEqual(matches(groups["bundle-regional-services"], "sub.example.org"), fmt == "shadowrocket")
            other = path.with_name("second.json")
            other.write_text(json.dumps(dict(groups=["global-core"], domain_suffix=["example.org"])))
            with self.assertRaisesRegex(ValueError, "Overlap"):
                collect(root)
            path.unlink()
            collect(root)

    def test_reject_invalid_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            for entry in ["", "127.0.0.1", "https://example.com", "example.com,A", "x.local", "a@b.org", "bad.cn"]:
                path.write_text(json.dumps({"groups": ["global-core"], "domain": [entry]}))
                with self.assertRaises(ValueError):
                    read_category(path)
