# Static website maintenance

Only nine files under `docs/` are candidates for publication. They match the historical static site. A human must still verify rights for any release.

| Approved paths | Responsibility |
| --- | --- |
| `.nojekyll`, `index.html`, `mark.svg`, `style.css` | Static entry, brand and styles |
| `app.js` | Dashboard and local JSON loading |
| `quote.html`, `quote.js` | External opt-in widget frame for the public site |
| `snapshot.json`, `bonds.json` | Reviewed historical statements, Treasury and bond data |

The [validator](../../scripts/check_site.py) compares the complete file set and exact bytes against [reviewed hashes](../../scripts/site-sha256.json). Links, nested files, additional files, missing assets and changed bytes fail. Empty folders have no Git content. Never add environment files, keys, databases, reports, traces, logs, CSV, arbitrary JSON, bundles, wheels or private documentation. A hash is a change detector, not a license or privacy assessment.

## Deployment evidence

On December 18, 2026 the then-current successful [GitHub Pages build and deployment](https://github.com/jacobchrono/agentic_build/actions/runs/50246222347) checked out public branch `main` at `d3263e7` and built `./docs` into `./docs/_site`. The [build log](https://github.com/jacobchrono/agentic_build/actions/runs/50246222347/job/154970417344) listed a historical Git bundle in its artifact. A headers-only check of the published root returned 404 while the bundle returned 200. A missing homepage does not protect other files.

The local allowlist cannot change that deployment. Before sharing the site, review the historical release contents and any exposure privately. Have the owner authorize remediation, then verify the live page and removal of historical artifacts separately. The build record establishes the deployed source. The administrative settings screen requires sign-in.

## Change procedure from the root

1. Follow the [local Git workflow](../development/GIT_WORKFLOW.md) and inspect the checkout before editing. Keep the old version and all candidate data privately. Follow [refresh](../data/DATA_MANAGEMENT.md). Inspect changes for private fields, credentials, scripts and unapproved URLs. Reconcile counts, dates, accession IDs and derived values. Do not copy an entire release into the site.
2. After explicit content approval, update only the reviewed files. Run `git diff --stat -- docs` and `git status --short --ignored -- docs`. Obtain each reviewed hash with `(Get-FileHash .\docs\app.js -Algorithm SHA256).Hash.ToLowerInvariant()` substituting the actual path. Update only corresponding entries in the manifest after review. Keep byte endings intact. Check both public and private widget behavior when changing JavaScript.
3. Run `python scripts/check_site.py`, `node --check docs/app.js`, `node --check docs/quote.js` and the [test suite](../development/TESTING.md). Preview with `.\aegis.ps1 dashboard`. Check issuer switching, sources, annual and quarterly views, rates, grouped bonds, missing fields and narrow layouts. Local preview disables third-party frames. Use Ctrl+C to finish.
4. Review the exact release diff. Confirm the selected branch or workflow in [Settings / Pages](https://github.com/jacobchrono/agentic_build/settings/pages) before any separately approved deployment. Restrict publication to the nine files. The test workflow has no publishing step.

Anything committed to a public repository can be read independently of Pages. Removing a file from the current tree leaves older commits and existing deployments accessible. See [security](../../SECURITY.md).
