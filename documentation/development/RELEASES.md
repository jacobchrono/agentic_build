# Local release preparation

Require the [lab](../DEMO.md) module, data generator, model code, HTML, guide, bootstrap and tests in source kits. Check the installed package resource and run lab validation offline before distribution. Never include its generated catalog or exports.

The checkout is authoritative. The editable installation relies on its source and public assets. A source archive is for review and connected installation. A platform kit adds dependency wheels. Keep both on private storage pending license and content review. GitHub Releases would expose material publicly in this repository. No script uploads anything.

## Source candidate

From a clean reviewed commit, run [verification](TESTING.md). Review version, [notes](../../CHANGELOG.md), package data and [explicit file list](../../scripts/release-files.txt). Add new source paths only after inspection. Do not include personal configuration, secrets, private data, generated reports, internal reviews or unlicensed inputs. Run `python scripts/release.py release/source.zip`. It reads committed files, verifies archived bytes and embeds a version, commit and SHA-256 inventory. It refuses existing output. Retain the printed digest separately. A local build is only a candidate.

## Platform kit

Use a trusted connected build host matching the target platform, architecture and CPython 3.12. Use its installed Python with pip, not an unrelated interpreter. The following preparation explicitly downloads locked dependencies from the configured package index. Use only when approved. No financial data or inference is involved.

```powershell
$build = Join-Path $env:TEMP ("aegis-kit-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $build
uv export --locked --no-emit-project --format requirements-txt --output-file "$build\requirements.txt"
py -3.12 -m pip download --no-deps --only-binary=:all: --require-hashes -r "$build\requirements.txt" -d "$build\wheels"
py -3.12 scripts/release.py release/windows-cp312.zip --wheels "$build\wheels"
```

On Linux from the root use Bash with `build=$(mktemp -d)`, repeat the export using `"$build/requirements.txt"`, use `python3.12 -m pip download --no-deps --only-binary=:all: --require-hashes -r "$build/requirements.txt" -d "$build/wheels"` and `python3.12 scripts/release.py release/linux-cp312.zip --wheels "$build/wheels"`. Record the exact target OS and architecture in the receipt. Keep dev dependencies for offline tests. Pure `py3-none-any` wheels may be portable. Compiled Windows and manylinux wheels cannot be interchanged. If a binary is unavailable, stop and resolve compatibility on the build host.

The builder verifies wheel names and hashes against the lock and checks direct dependency presence. It cannot establish runtime or transitive compatibility on its own. Inspect the manifest, verify the external digest, extract to a fresh offline target, complete [offline installation](../getting-started/OFFLINE_SETUP.md), tests and [recovery rehearsal](../operations/BACKUP_AND_RECOVERY.md). Validate locked versions, launch, reports and asset loading. Do not mark an artifact distributable until all checks and redistribution review pass.
