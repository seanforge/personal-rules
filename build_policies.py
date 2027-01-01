"""Compile standalone sing-box matchers. No deployment configuration is read."""
import hashlib
import ipaddress
import json
import re
import subprocess
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICIES = ("client-direct", "client-high-volume", "client-daily",
            "server-datacenter", "server-isp")
SOURCES = {
    "site": ("MetaCubeX/meta-rules-dat", "sing", "geo/geosite/{0}.json"),
    "geoip": ("MetaCubeX/meta-rules-dat", "sing", "geo/geoip/{0}.json"),
    "syn": ("SynlenceLab/SynlenceRule", "main", "Rules/SingBox/{0}/{0}.json"),
}
FIELDS = {"domain", "domain_suffix", "domain_keyword", "domain_regex", "ip_cidr"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_!@.-]*")


def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=40) as response:
                data = response.read(16 * 1024 * 1024 + 1)
            if not 0 < len(data) <= 16 * 1024 * 1024:
                raise ValueError("Invalid source size")
            return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def rules_from_source(data):
    doc = json.loads(data)
    rules = doc.get("rules")
    if doc.get("version") not in (1, 2, 3) or not isinstance(rules, list) or not rules:
        raise ValueError("Invalid upstream document")
    for rule in rules:
        check_rule(rule)
    return rules


def check_rule(rule):
    if not isinstance(rule, dict) or not isinstance(rule.get("invert", False), bool):
        raise ValueError("Invalid matcher")
    if rule.get("type") == "logical":
        if (rule.get("mode") not in ("and", "or") or not rule.get("rules")
                or set(rule) - {"type", "mode", "rules", "invert"}):
            raise ValueError("Invalid logical rule")
        for child in rule["rules"]:
            check_rule(child)
        return
    if rule.get("type", "default") != "default" or set(rule) - FIELDS - {"type", "invert"}:
        raise ValueError("Unsupported matcher")
    if not FIELDS.intersection(rule):
        raise ValueError("Empty matcher")
    for key in FIELDS.intersection(rule):
        items = rule[key]
        if isinstance(items, str):
            items = [items]
        if not isinstance(items, list) or not items or not all(isinstance(v, str) and v for v in items):
            raise ValueError("Invalid matcher values")


class Upstream:
    def __init__(self, refs):
        self.revisions = {}
        for kind in sorted({r.split(":")[0] for r in refs}):
            repo, branch, _ = SOURCES[kind]
            if repo not in self.revisions:
                url = f"https://api.github.com/repos/{repo}/commits/{branch}"
                sha = json.loads(get(url))["sha"]
                if not re.fullmatch("[0-9a-f]{40}", sha):
                    raise ValueError("Invalid revision")
                self.revisions[repo] = sha
                print(repo, sha, flush=True)

    def __call__(self, ref):
        kind, name = ref.split(":")
        repo, _, template = SOURCES[kind]
        path = template.format(name)
        raw = get(f"https://raw.githubusercontent.com/{repo}/{self.revisions[repo]}/{path}")
        rules = rules_from_source(raw)
        print(ref, len(raw), hashlib.sha256(raw).hexdigest(), flush=True)
        return rules


def combine(rules, mode="or"):
    if not rules:
        raise ValueError("Empty expression")
    if len(rules) == 1:
        return rules[0]
    return {"type": "logical", "mode": mode, "rules": rules}


def special_suffixes():
    """Local names, reserved TLDs and special-use reverse zones."""
    names = set("example internal invalid lan local localdomain localhost test home.arpa".split())
    zones = set("10 127 168.192 254.169 2.0.192 100.51.198 113.0.203 255.255.255.255".split())
    zones.update(f"{n}.172" for n in range(16, 32))
    zones.update(f"{n}.100" for n in range(64, 128))
    names.update(f"{zone}.in-addr.arpa" for zone in zones)
    names.update(f"{n}.e.f.ip6.arpa" for n in "89ab")
    names.update({"d.f.ip6.arpa", "8.b.d.0.1.0.0.2.ip6.arpa",
                  ipaddress.ip_address("::1").reverse_pointer})
    return names


def inline(node):
    if set(node) - FIELDS - {"include", "exclude"}:
        raise ValueError("Unknown policy field")
    rule = {}
    for key in sorted(FIELDS.intersection(node)):
        values = node[key]
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError("Expected a list of strings")
        for value in values:
            if key == "ip_cidr":
                net = ipaddress.ip_network(value)
                if not net.is_global or net.is_multicast:
                    raise ValueError("Expected public network")
            elif key in ("domain", "domain_suffix"):
                if key == "domain_suffix" and value in {"cn", "alipay"}:
                    continue
                labels = value.encode("idna").decode().split(".")
                if (len(labels) < 2 or len(value) > 253 or labels[-1].isdigit()
                        or labels[-1] in {"internal", "local", "lan", "localhost", "arpa"}
                        or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s)
                                   for s in labels)):
                    raise ValueError("Invalid public domain")
        if values:
            rule[key] = sorted(set(values))
    return rule


class Resolver:
    def __init__(self, definitions):
        self.definitions = definitions
        self.remote = set()
        self.cache = {}

    def expand(self, node, stack=()):
        if isinstance(node, str):
            if node in stack:
                raise ValueError("Circular reference: " + " -> ".join((*stack, node)))
            if node in self.cache:
                return self.cache[node]
            kind, _, name = node.partition(":")
            if not NAME.fullmatch(name) or ".." in name:
                raise ValueError("Invalid reference")
            if node == "builtin:special-use":
                return [{"domain_suffix": sorted(special_suffixes())}]
            if kind in SOURCES:
                self.remote.add(node)
                return [node]  # placeholder for the dependency discovery pass
            if node not in self.definitions:
                raise ValueError("Unknown reference: " + node)
            self.cache[node] = self.expand(self.definitions[node], (*stack, node))
            return self.cache[node]
        if not isinstance(node, dict):
            raise ValueError("Expected policy object")
        rule = inline(node)
        positive = [rule] if rule else []
        negative = []
        for field, target in (("include", positive), ("exclude", negative)):
            if not isinstance(node.get(field, []), list):
                raise ValueError("Expected reference list")
            for child in node.get(field, []):
                for item in self.expand(child, stack):
                    if item not in target:
                        target.append(item)
        if not positive:
            raise ValueError("Empty policy")
        if not negative:
            return positive
        deny = {"type": "logical", "mode": "or", "invert": True, "rules": negative}
        return [combine([combine(positive), deny], "and")]

    def resolve(self, policies, upstream=Upstream):
        for node in policies.values():
            self.expand(node)
        refs = sorted(self.remote)
        fetch = upstream(refs)
        self.cache.clear()
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.cache.update(zip(refs, pool.map(fetch, refs)))
        return {name: self.expand(node) for name, node in policies.items()}


def load_policies(folder):
    def read(p):
        return json.loads(p.read_text(encoding="utf-8"))
    definitions = {"shared:" + k: v for k, v in read(folder / "common.json").items()}
    definitions.update({"category:" + p.stem: read(p) for p in (folder / "shared").glob("*.json")})
    return Resolver(definitions), {k: read(folder / (k + ".json")) for k in POLICIES}


def build(root=ROOT, upstream=Upstream):
    resolver, policies = load_policies(root / "policies")
    result = resolver.resolve(policies, upstream)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        for name, rules in result.items():
            for rule in rules:
                check_rule(rule)
            src = stage / (name + ".json")
            src.write_text(json.dumps({"version": 3, "rules": rules}, sort_keys=True))
            subprocess.run(["sing-box", "rule-set", "compile", str(src),
                            "-o", str(src.with_suffix(".srs"))], check=True)
        dest = root / "dist"
        dest.mkdir(exist_ok=True)
        for name in POLICIES:
            (stage / (name + ".srs")).replace(dest / (name + ".srs"))


if __name__ == "__main__":
    build()
