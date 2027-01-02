import unittest

from build import ROOT, GROUPS, collect


def matches(rule, host):
    return host in rule.get("domain", []) or any(
        host == d or host.endswith("." + d) for d in rule.get("domain_suffix", [])
    )


class TestServiceHostnames(unittest.TestCase):
    def test_exact_membership(self):
        for bundles in collect(ROOT / "domains").values():
            for host in ("login.live.com", "login.microsoft.com", "login.microsoftonline.com"):
                self.assertEqual({g for g in GROUPS if matches(bundles[g], host)},
                                 {"server-account-services"})
            for host in ("live.com", "microsoft.com", "microsoftonline.com", "sub.login.microsoftonline.com", "login.microsoft.com.example.org", "www.microsoft.com"):
                self.assertFalse(matches(bundles["server-account-services"], host))
