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
        names = GROUPS | {"bundle-" + g.split("-", 1)[1] for g in GROUPS} | {"etsy"}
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
        for rules in bundles.values():
            for group in GROUPS:
                self.assertEqual(rules[group], rules["bundle-" + group.split("-", 1)[1]])
        for name, rule in bundles["shadowrocket"].items():
            listing = ROOT / "shadowrocket" / (name + ".list")
            lines = ["DOMAIN," + d for d in rule.get("domain", [])]
            lines += ["DOMAIN-SUFFIX," + d for d in rule.get("domain_suffix", [])]
            self.assertCountEqual(listing.read_text().splitlines(), lines)

    def test_krisha_suffix(self):
        for rules in collect(ROOT / "domains").values():
            for host in ("krisha.kz", "www.krisha.kz"):
                self.assertEqual({g for g in GROUPS if matches(rules[g], host)},
                                 {"server-consumer-services"})
            for host in ("notkrisha.kz", "krisha.kz.example.org"):
                self.assertFalse(matches(rules["server-consumer-services"], host))

    def test_membership(self):
        for rules in collect(ROOT / "domains").values():
            for domain, second in [("etsy.com", "server-account-services"), ("etsystatic.com", "server-account-services"),
                                   ("openai.com", "server-content-delivery"), ("oaiusercontent.com", "server-content-delivery")]:
                for host in (domain, "sub." + domain):
                    self.assertEqual({g for g, r in rules.items() if g in GROUPS and matches(r, host)},
                                     {"client-high-volume", second})
            self.assertFalse(matches(rules["client-high-volume"], "browser-intake-datadoghq.com"))
            self.assertTrue(matches(rules["client-platform-exceptions"], "browser-intake-datadoghq.com"))

    def test_discovery_formats_and_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "domains"
            shutil.copytree(ROOT / "domains", root)
            path = root / "new" / "sample.json"
            path.parent.mkdir()
            data = dict(groups=["client-regional-services"], formats=["shadowrocket"], domain=["sub.example.org"])
            path.write_text(json.dumps(data))
            sets = collect(root)
            for fmt, groups in sets.items():
                self.assertEqual(matches(groups["client-regional-services"], "sub.example.org"), fmt == "shadowrocket")
            other = path.with_name("second.json")
            other.write_text(json.dumps(dict(groups=["client-global-core"], domain_suffix=["example.org"])))
            with self.assertRaisesRegex(ValueError, "Overlap"):
                collect(root)
            path.unlink()
            collect(root)

    def test_wells_fargo_alternate_host(self):
        for rules in collect(ROOT / "domains").values():
            account = rules["server-account-services"]
            self.assertTrue(matches(account, "wf.com"))
            for host in ("sub.wf.com", "media.wf.com", "wf.com.example.org", "notwf.com"):
                self.assertFalse(matches(account, host))
            self.assertTrue(matches(account, "www.wellsfargo.com"))
            self.assertFalse(matches(rules["server-content-delivery"], "wf.com"))

    def test_discord_service_hosts(self):
        for rules in collect(ROOT / "domains").values():
            for host in ("discord.com", "discord.gg", "gateway.discord.gg"):
                self.assertEqual({g for g in GROUPS if matches(rules[g], host)},
                                 {"server-consumer-services"})
            for host in ("updates.discord.com", "cdn.discordapp.com", "discord.media",
                         "sub.discord.gg", "notdiscord.com", "discord.com.example.org"):
                self.assertFalse(matches(rules["server-consumer-services"], host))

    def test_reject_invalid_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            for entry in ["", "127.0.0.1", "https://example.com", "example.com,A", "x.local", "a@b.org", "bad.cn"]:
                path.write_text(json.dumps({"groups": ["client-global-core"], "domain": [entry]}))
                with self.assertRaises(ValueError):
                    read_category(path)
