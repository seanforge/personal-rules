import unittest

from build import ROOT, GROUPS, collect


def matches(rule, host):
    return host in rule.get("domain", []) or any(
        host == d or host.endswith("." + d) for d in rule.get("domain_suffix", [])
    )


class TestServiceHostnames(unittest.TestCase):
    def test_exact_membership(self):
        for bundles in collect(ROOT / "domains").values():
            for host in ("www.gogetsy.com",):
                self.assertEqual({g for g in GROUPS if matches(bundles[g], host)},
                                 {"client-high-volume"})
            for host in ("gogetsy.com", "sub.www.gogetsy.com", "notgogetsy.com", "www.gogetsy.com.example.org"):
                self.assertFalse(matches(bundles["client-high-volume"], host))
