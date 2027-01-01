import subprocess
import unittest
from unittest.mock import patch

from build_policies import ROOT, POLICIES, Resolver, build, inline, rules_from_source


class Policies(unittest.TestCase):
    def test_nested_reuse(self):
        definitions = {"shared:a": {"include": ["site:example"]},
                       "shared:b": {"include": ["shared:a", "site:example"]}}
        calls = []
        rule = {"domain": ["example.org"]}

        def fetch(ref):
            calls.append(ref)
            return [rule]

        result = Resolver(definitions).resolve(
            {"one": "shared:a", "two": "shared:b"}, lambda refs: fetch)
        self.assertEqual(calls, ["site:example"])
        self.assertEqual(result, {"one": [rule], "two": [rule]})

    def test_special_use(self):
        rule, = Resolver({}).expand("builtin:special-use")
        names = set(rule["domain_suffix"])
        self.assertEqual(len(names), 104)
        self.assertIn("home.arpa", names)
        self.assertIn("localhost", names)
        self.assertNotIn("arpa", names)
        self.assertNotIn("com", names)

    def test_invalid_references(self):
        for ref in ["shared:missing", "site:../bad", "shared:cycle", {}, {"include": "bad"}]:
            with self.assertRaises(ValueError):
                Resolver({"shared:cycle": {"include": ["shared:cycle"]}}).expand(ref)

    def test_public_entries(self):
        self.assertEqual(inline({"ip_cidr": ["8.8.8.0/24"]}), {"ip_cidr": ["8.8.8.0/24"]})
        for bad in [{"ip_cidr": ["::1/128"]}, {"domain": ["invalid"]}, {"typo": []}]:
            with self.assertRaises(ValueError):
                inline(bad)

    def test_invalid_source(self):
        for raw in ['{}', '{"version":3,"rules":[]}', '{"version":3,"rules":[{}]}',
                    '{"version":3,"rules":[{"outbound":"unknown"}]}']:
            with self.assertRaises(ValueError):
                rules_from_source(raw)

    def test_compile_failure_preserves_outputs(self):
        def fake(refs):
            return lambda ref: [{"domain": ["example.org"]}]

        with patch("build_policies.subprocess.run", side_effect=[None, OSError]), \
                patch("build_policies.Path.replace") as replace:
            with self.assertRaises(OSError):
                build(upstream=fake)
            replace.assert_not_called()


@unittest.skipUnless((ROOT / "dist").exists(), "build policies first")
class Compiled(unittest.TestCase):
    def test_files(self):
        self.assertEqual({f.stem for f in (ROOT / "dist").glob("*.srs")}, set(POLICIES))

    def test_first_match(self):
        def first(names, host):
            for name in names:
                path = ROOT / "dist" / (name + ".srs")
                result = subprocess.check_output(["sing-box", "rule-set", "match", "-f",
                                                  "binary", str(path), host], stderr=subprocess.STDOUT)
                if b"match rules." in result:
                    return name

        for host, client, server in [
            ("example.cn", "direct", None),
            ("example.alipay", "direct", None),
            ("example.local", "direct", None),
            ("example.home.arpa", "direct", None),
            ("www.baidu.com", "direct", None),
            ("github.com", "daily", "datacenter"),
            ("chatgpt.com", "high-volume", "datacenter"),
            ("www.etsy.com", "high-volume", "isp"),
            ("venmo.s3.amazonaws.com", "daily", "isp"),
            ("other.s3.amazonaws.com", "daily", "datacenter"),
        ]:
            with self.subTest(host=host):
                self.assertEqual(first(POLICIES[:3], host), "client-" + client)
                if server:
                    self.assertEqual(first(POLICIES[3:], host), "server-" + server)
