# Domain sets

Edit the category files in [domains](domains). `domain_suffix` matches a domain and its subdomains. `domain` matches only the specified hostname.

[sing-box](sing-box) provides JSON and compiled SRS files. [Shadowrocket](shadowrocket) provides LIST files. GitHub Actions builds and checks all three formats on changes to main.

Each file declares one or more `groups`. See [misc](domains/misc) for the eight fixed names and optional additions. Set `formats` to a subset of `["sing-box", "shadowrocket"]` when needed. New JSON files are picked up recursively. Use the five `client-*` groups on devices and the three `server-*` groups on servers. Previous `bundle-*` and standalone Etsy URLs remain available for compatibility.

To build locally, run `python3 build.py` with sing-box 1.12.14 on PATH.

## Sources

- [FDIC BankFind](https://banks.data.fdic.gov/bankfind-suite/) and curated financial service domains
- Selected and adjusted entries from [SynlenceRule](https://github.com/SynlenceLab/SynlenceRule) and [MetaCubeX](https://github.com/MetaCubeX/meta-rules-dat)

See [LICENSE](LICENSE) for the GNU GPL v3 terms.
