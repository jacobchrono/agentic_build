# Static website maintenance

Only nine files under `docs/` are candidates for publication. They match the historical static site. A human must still verify rights for any release.

| Approved paths | Responsibility |
| --- | --- |
| `.nojekyll`, `index.html`, `mark.svg`, `style.css` | Static entry, brand and styles |
| `app.js` | Dashboard and local JSON loading |
| `quote.html`, `quote.js` | External opt-in widget frame for the public site |
| `snapshot.json`, `bonds.json` | Reviewed historical statements, Treasury and bond data |

The [validator](../../scripts/check_site.py) compares the complete file set and exact bytes against [reviewed hashes](../../scripts/site-sha256.json). Links, nested files, additional files, missing assets and changed bytes fail. Empty folders have no Git content. Never add environment files, keys, databases, reports, traces, logs, CSV, arbitrary JSON, bundles, wheels or private documentation. A hash is a change detector, not a license or privacy assessment.

## Change procedure from the root

1. Work on a branch. Keep the old version and all candidate data privately. Follow [refresh](../data/DATA_MANAGEMENT.md). Inspect changes for private fields, credentials, scripts and unapproved URLs. Reconcile counts, dates, accession IDs and derived values. Do not copy an entire release into the site.
2. After explicit content approval, update only the reviewed files. Run `git diff --stat -- docs` and `git status --short --ignored -- docs`. Obtain each reviewed hash with `(Get-FileHash .\docs\app.js -Algorithm SHA256).Hash.ToLowerInvariant()` substituting the actual path. Update only corresponding entries in the manifest after review. Keep byte endings intact. Check both public and private widget behavior when changing JavaScript.
3. Run `python scripts/check_site.py`, `node --check docs/app.js`, `node --check docs/quote.js` and the [test suite](../development/TESTING.md). Preview with `.\aegis.ps1 dashboard`. Check issuer switching, sources, annual and quarterly views, rates, grouped bonds, missing fields and narrow layouts. Local preview disables third-party frames. Use Ctrl+C to finish.
4. Review the exact release diff. GitHub metadata identified a public repository. The active Pages branch, directory or artifact was not verified. Confirm Settings → Pages and the selected workflow or branch before any separately approved deployment. Restrict publication to the nine files. The test workflow has no publishing step.

Anything committed to a public repository can be read independently of Pages. Removing a file from the current tree leaves older commits and existing deployments accessible. See [security](../../SECURITY.md).
