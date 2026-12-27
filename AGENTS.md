# Domain set maintenance

Keep this repository public-safe. Publish only public domain classifications and their build logic. Keep private network addresses, credentials, private hostnames, traffic logs, device identities and routing decisions out of files, examples, commit messages and CI output.

## Maintain V2

- Edit only public classifications in `policies/`. Keep V1 sources, tests and published files frozen. Do not regenerate V1.
- Check exact hosts and parent suffixes across categories. Keep shared CDN exceptions narrow. Review membership independently for both layers and test first-match order as documented in README.md.
- Inspect upstream ownership, scope, licensing, additions and removals before changing references. Keep remote inputs limited to the public repositories in build_policies.py.
- Use the pinned compiler in .github/workflows/build.yml. Run both build and test commands in README.md. Add regression tests for exceptions, subdomains and neighboring hosts.
- Commit sources only. PRs verify without publishing. Only a verified main build may update rules-v2. Check all five subscription paths after publication.
