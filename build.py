"""Build domain-only subscriptions from reviewed category files."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def read_category(path):
    source = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(source, dict) or not source or set(source) - {"domain", "domain_suffix"}:
        raise ValueError(f"Expected domain fields in {path.name}")
    seen = set()
    for entries in source.values():
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"Empty or invalid list in {path.name}")
        for domain in entries:
            labels = domain.encode("idna").decode().split(".")
            if (domain in seen or domain != domain.lower() or len(domain) > 253
                    or len(labels) < 2 or not all(LABEL.fullmatch(label) for label in labels)
                    or labels[-1].isdigit() or labels[-1] in {"internal", "lan", "local", "arpa"}):
                raise ValueError(f"Invalid or duplicate domain in {path.name}")
            if path.parent.name != "regional" and labels[-1] == "cn":
                raise ValueError(f"Unexpected regional entry in {path.name}")
            seen.add(domain)
    return source


def publish(name, rule, compiler):
    source = ROOT / "sing-box" / f"{name}.json"
    binary = source.with_suffix(".srs")
    listing = ROOT / "shadowrocket" / f"{name}.list"
    source.write_text(json.dumps({"version": 3, "rules": [rule]}, indent=2, ensure_ascii=False) + "\n")
    lines = []
    for field, domains in rule.items():
        kind = "DOMAIN" if field == "domain" else "DOMAIN-SUFFIX"
        lines.extend(f"{kind},{domain}\n" for domain in domains)
    listing.write_text("".join(lines), encoding="utf-8")
    subprocess.run([compiler, "rule-set", "compile", str(source), "-o", str(binary)], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default="sing-box")
    args = parser.parse_args()
    categories = {}
    for path in sorted((ROOT / "domains").glob("*/*.json")):
        if path.stem in categories or not re.fullmatch("[a-z][a-z0-9-]*", path.stem):
            raise ValueError("Category names must be unique lowercase slugs")
        categories[path.stem] = read_category(path)
    if not {"etsy.com", "etsy.me", "etsystatic.com"} <= set(categories["etsy"]["domain_suffix"]):
        raise ValueError("Missing Etsy domain")
    for directory in ("sing-box", "shadowrocket"):
        (ROOT / directory).mkdir(exist_ok=True)
    for name, rule in categories.items():
        publish(name, rule, args.compiler)
    print(f"Built {len(categories)} categories")


if __name__ == "__main__":
    main()
