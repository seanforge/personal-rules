"""Build domain-only subscriptions from reviewed category files."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


GROUPS = {
    "client-platform-exceptions", "client-regional-services", "client-high-volume", "client-global-core",
    "client-global-services", "server-account-services", "server-content-delivery", "server-consumer-services",
}
FORMATS = ("sing-box", "shadowrocket")
FIELDS = ("domain", "domain_suffix")


def read_category(path):
    source = json.loads(path.read_text(encoding="utf-8"))
    groups = source.pop("groups", None)
    formats = source.pop("formats", list(FORMATS))
    if not isinstance(groups, list) or not groups or set(groups) - GROUPS:
        raise ValueError(f"Invalid groups in {path.name}")
    if not isinstance(formats, list) or not formats or set(formats) - set(FORMATS):
        raise ValueError(f"Invalid formats in {path.name}")
    if not isinstance(source, dict) or not source or set(source) - {"domain", "domain_suffix"}:
        raise ValueError(f"Expected domain fields in {path.name}")
    seen = set()
    for entries in source.values():
        if not isinstance(entries, list) or (not entries and path.parent.name != "misc"):
            raise ValueError(f"Empty or invalid list in {path.name}")
        for domain in entries:
            labels = domain.encode("idna").decode().split(".")
            if (domain in seen or domain != domain.lower() or len(domain) > 253
                    or len(labels) < 2 or not all(LABEL.fullmatch(label) for label in labels)
                    or labels[-1].isdigit() or labels[-1] in {"internal", "lan", "local", "invalid", "localhost", "arpa"}):
                raise ValueError(f"Invalid or duplicate domain in {path.name}")
            if groups != ["client-regional-services"] and labels[-1] == "cn":
                raise ValueError(f"Unexpected regional entry in {path.name}")
            seen.add(domain)
    return groups, formats, source


# A specific hostname may intentionally coexist with a broader suffix.
EXCEPTIONS = {
    # The desktop package repository is distinct from the general Claude service.
    ("server-content-delivery", "domain", "downloads.claude.ai", "server-consumer-services", "claude.ai"),
    ("client-regional-services", "domain", "steampipe.steamcontent.tnkjmec.com", "client-global-services", "steamcontent.tnkjmec.com"),
    ("server-account-services", "domain", "venmo.s3.amazonaws.com", "server-content-delivery", "amazonaws.com"),
    ("server-content-delivery", "domain_suffix", "aws.amazon.com", "server-consumer-services", "amazon.com"),
}


def check_pair(bundles, group, other):
    target = bundles[other]
    for kind, values in bundles[group].items():
        for name in values:
            parent = name
            while parent:
                if parent in target["domain_suffix"] or (name == parent and name in target["domain"]):
                    if (group, kind, name, other, parent) not in EXCEPTIONS:
                        raise ValueError(f"Overlap: {group}/{name} and {other}/{parent}")
                parent = parent.partition(".")[2]


def check_overlap(bundles):
    pairs = {
        "client-regional-services": ["client-platform-exceptions", "client-high-volume", "client-global-core", "client-global-services"],
        "client-high-volume": ["client-platform-exceptions", "client-global-core", "client-global-services"],
        "server-content-delivery": ["server-account-services", "server-consumer-services"],
    }
    for group, others in pairs.items():
        for other in others:
            check_pair(bundles, group, other)
            check_pair(bundles, other, group)


def collect(directory):
    bundles = {fmt: {group: {key: set() for key in FIELDS} for group in GROUPS}
               for fmt in FORMATS}
    legacy = None
    for path in sorted(directory.rglob("*.json")):
        groups, formats, source = read_category(path)
        if path.stem == "etsy":
            if legacy or set(groups) != {"client-high-volume", "server-account-services"} or set(formats) != set(FORMATS):
                raise ValueError("Invalid Etsy compatibility source")
            legacy = source
        for fmt in formats:
            for group in groups:
                for key, values in source.items():
                    bundles[fmt][group][key].update(values)
    if not legacy or not {"etsy.com", "etsy.me", "etsystatic.com"} <= set(legacy.get("domain_suffix", [])):
        raise ValueError("Missing Etsy domain")
    for fmt, groups in bundles.items():
        check_overlap(groups)
        outputs = {"etsy": legacy}
        for group, rule in sorted(groups.items()):
            rule["domain"] -= rule["domain_suffix"]
            if not any(rule.values()):
                raise ValueError(f"Empty bundle {fmt}/{group}")
            outputs[group] = {k: sorted(v) for k, v in rule.items() if v}
            # Keep the previous subscription URLs synchronized during migration.
            outputs["bundle-" + group.split("-", 1)[1]] = outputs[group]
        bundles[fmt] = outputs
    return bundles


def build(root, compiler):
    bundles = collect(root / "domains")
    box, rocket = root / "sing-box", root / "shadowrocket"
    box.mkdir(exist_ok=True)
    rocket.mkdir(exist_ok=True)
    for name, rule in bundles["sing-box"].items():
        source = box / f"{name}.json"
        source.write_text(json.dumps({"version": 3, "rules": [rule]}, indent=2, ensure_ascii=False) + "\n")
        subprocess.run([compiler, "rule-set", "compile", str(source), "-o", str(source.with_suffix(".srs"))], check=True)
    for name, rule in bundles["shadowrocket"].items():
        lines = [f"DOMAIN,{d}\n" for d in rule.get("domain", [])]
        lines += [f"DOMAIN-SUFFIX,{d}\n" for d in rule.get("domain_suffix", [])]
        (rocket / f"{name}.list").write_text("".join(lines), encoding="utf-8")
    for folder, pattern in ((box, "*.json"), (box, "*.srs"), (rocket, "*.list")):
        for path in folder.glob(pattern):
            if path.stem not in bundles[folder.name]:
                path.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default="sing-box")
    build(ROOT, parser.parse_args().compiler)
