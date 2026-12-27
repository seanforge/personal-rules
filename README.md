# Standalone sing-box rule sets

V2 publishes five binary files at the root of the `rules-v2` branch.
Use `https://raw.githubusercontent.com/<owner>/<repo>/rules-v2/<name>.srs` after the first successful main build.

Within each layer, evaluate from left to right. Overlap is intentional.

- Client — `client-direct` → `client-high-volume` → `client-daily`
- Server — `server-datacenter` → `server-isp`

The files classify destinations. Configure actions, defaults, local overrides, authentication, port rules and DNS separately. Keep domain matching ahead of any IP-only fallback. The direct set includes network ranges and can only match those when the destination address is available. Keep separate DNS classifications where services in one set need different resolvers.

## Edit

Edit the five [policies](policies) directly or reuse groups in [common.json](policies/common.json).
A policy can combine public entries with nested references. For example,

```json
{
  "domain": ["static.example.org"],
  "domain_suffix": ["example.net"],
  "include": ["shared:media", "site:github"],
  "exclude": ["category:etsy"]
}
```

`domain` matches an exact host. `domain_suffix` includes subdomains. Use `ip_cidr` for public networks.
Each node matches its own entries or any include, minus any exclude. Exclusions are scoped to that node.
`category:name` reads `policies/shared/name.json` and `shared:name` reads a group in `common.json`.
`site:` and `geoip:` use MetaCubeX geosite and geoip. `syn:` uses SynlenceRule.
`builtin:special-use` expands local names, reserved suffixes and special-use reverse zones in the regional group. The regional TLDs are explicit suffixes in the same group, ahead of broader classifications.
References are resolved at build time. Each upstream repository is pinned to one revision per run.

## Build

With Python 3.12 and sing-box 1.12.14 on PATH, run

```sh
python3 build_policies.py
python3 -m unittest discover -s tests -p test_policies.py
```

Actions verifies pull requests. Relevant pushes to main, daily runs at 19:17 UTC and manual runs on main publish the five tested files together when changed.
Failed builds leave the previous release in place. Automatic publication stops if a file shrinks by more than half. Inspect the input changes before using a manual run to accept that reduction.

V1 is frozen. Existing files under `sing-box/` and `shadowrocket/` remain at their original paths. V2 does not read `domains/` or run `build.py`.

## Sources

- [FDIC BankFind](https://banks.data.fdic.gov/bankfind-suite/) and curated financial service domains
- Selected and adjusted entries from [SynlenceRule](https://github.com/SynlenceLab/SynlenceRule) and [MetaCubeX](https://github.com/MetaCubeX/meta-rules-dat)

See [LICENSE](LICENSE) for the GNU GPL v3 terms.
