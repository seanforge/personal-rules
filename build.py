"""Generate equivalent domain suffix lists for both clients."""
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
domains = (root / "etsy.txt").read_text().splitlines()
if not {"etsy.com", "etsystatic.com", "etsy.me"}.issubset(domains):
    raise SystemExit("Missing a required Etsy domain")
if len(set(domains)) != len(domains) or not all(
    re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", name) for name in domains
):
    raise SystemExit("Expected unique lowercase domains, one per line")
(root / "shadowrocket/etsy.list").write_text(
    "".join(f"DOMAIN-SUFFIX,{name}\n" for name in domains)
)
rules = {"version": 3, "rules": [{"domain_suffix": domains}]}
(root / "sing-box/etsy.json").write_text(json.dumps(rules, indent=2) + "\n")
