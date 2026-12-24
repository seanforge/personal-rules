# Domain set maintenance

Keep this repository public-safe. Publish only public domain classifications and their build logic. Keep private network addresses, credentials, private hostnames, traffic logs, device identities and routing decisions out of files, examples, commit messages and CI output.

## Change a domain

1. Search `domains/` for the hostname and its parent suffixes. Check the source and current ownership before importing entries. For upstream updates, inspect expanded includes and review additions **and removals**. Shared infrastructure needs a specific hostname and evidence of scope.
2. Choose the narrowest match using [README.md](README.md). Prefer an existing category. For a one-off addition use the corresponding file under [domains/misc](domains/misc). For a reusable category add a JSON file under `domains/`. The build discovers it recursively.
3. Choose client and server membership independently. `groups` and `formats` apply to every entry in a file. Split entries whose membership differs. Default to both formats and declare any format-specific exceptions in data. Review the equivalent upstream coverage before extending a format-only entry to both clients.
4. Keep public, lowercase hostnames in the two supported match fields. Use a registrable domain only when all its subdomains belong together. Keep `.cn` entries exclusively in `client-regional-services`. Check shared CDN, authentication, payment and telemetry hosts separately before including them in a vendor category.

| Stable bundle | Scope |
| --- | --- |
| `client-platform-exceptions` | Specific exceptions to wider platform classifications |
| `client-regional-services` | Mainland services and regional platform endpoints |
| `client-high-volume` | Explicitly grouped high-volume services |
| `client-global-core` | Core international services requiring distinct classification |
| `client-global-services` | Other international services |
| `server-account-services` | Account and transaction endpoints needing specific matches |
| `server-content-delivery` | Content delivery, downloads and software distribution |
| `server-consumer-services` | General consumer platforms |

Keep subscription names stable as categories evolve. Only `misc` may contain empty entry lists. Each aggregate must remain nonempty. Preserve standalone Etsy and `bundle-*` outputs until consumers have migrated. The build removes outputs it no longer recognizes.

## Verify and publish

- Review [build.py](build.py) for validation and overlap rules. Check the pairs defined by `check_overlap` in both directions. Other groups can legitimately share entries. Compare effective coverage against external subscriptions separately. Resolve unintended collisions at the source. For intentional parent/child overlaps, document the exact exception and add a regression in [tests/test_domains.py](tests/test_domains.py).
- Use the compiler pinned in [.github/workflows/build.yml](.github/workflows/build.yml). Run `python3 build.py` then `python3 -m unittest discover -s tests`. Check both formats for the intended host, a subdomain and a neighboring hostname that must stay outside. Account for each changed bundle, alias and deletion.
- Keep Etsy's standalone source and dual membership intact. Test that the legacy output still covers every entry in that source. Include regression cases for exact-host exceptions to broad suffixes and format-specific coverage.
- Commit source changes. Let CI publish generated files. Keep PR checks read-only and restrict publishing to verified main builds. After a release, verify the publishing commit and fetch the affected subscription URLs. Distinguish stale CDN responses from missing build output.
