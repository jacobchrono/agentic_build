# Historical documentation

Use [current procedures](../README.md) for daily operations. Historical material records design goals and earlier environments. Preserve it for context only.

The pre-consolidation Git commit is `d3263e71875ef644b9ba8ac2b851483a97515547`. From the root run `git ls-tree -r --name-only d3263e7 -- docs` to find prior paths. Use `git show d3263e7:README.md` for the former overview or `git show d3263e7:docs/Aegis-1.0-source/Aegis-1.0/Aegis-GitHub/aegis-capital/DECISIONS.md` for decisions. The same historical directory holds MASTER_SPEC, PLAN, STATUS, methodology, feature notes and earlier acceptance gates. Outer docs held distribution notes, checksums and a history bundle. The earlier assessment used `de48708`.

For a separate inspection checkout use `git worktree add --detach ../aegis-history d3263e7` if that folder does not exist. Never serve that historical directory. It includes the prior distributions and review documents. Keep the ignored private review archive backed up separately. Do not copy old instructions, status claims or packages back into the active website.
