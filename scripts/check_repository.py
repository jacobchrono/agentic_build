"""Offline Git inventory. Does not stage files or contact a remote."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args],
        cwd=ROOT,
        env={**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
    ).decode("utf8", "replace")


def main():
    print(
        git("status", "-sb"),
        git("rev-parse", "HEAD"),
        git("count-objects", "-vH"),
        sep="",
    )
    staged = set(git("diff", "--cached", "--name-only", "-z").split("\0"))
    failed = False
    records = git("ls-files", "-s", "-z").split("\0")
    ids = {record.split("\t", 1)[0].split()[1] for record in records if record}
    objects = subprocess.check_output(
        [
            "git",
            "cat-file",
            "--batch-check=%(objectname) %(objectsize)",
        ],
        cwd=ROOT,
        env={**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
        input="".join(oid + "\n" for oid in ids).encode(),
    )
    sizes = {
        oid: int(n)
        for oid, n in (line.split() for line in objects.decode().splitlines())
        if n.isdigit()
    }
    for record in records:
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, oid, stage = meta.split()
        p = Path(path)
        label = "staged" if path in staged else "tracked"
        if mode == "160000" or stage != "0":
            print(label, "Review nested repository or unresolved entry", repr(path))
            failed = True
            continue
        if (
            p.parts[0].lower()
            in {
                "release",
                "private",
                "docs-internal",
                ".venv",
                "credentials",
                "secrets",
            }
            or (p.name.lower().startswith(".env") and p.name != ".env.example")
            or p.suffix.lower()
            in {".whl", ".bundle", ".zip", ".pem", ".key", ".duckdb", ".db", ".sqlite"}
        ):
            print(label, "Review private or generated path", repr(path))
            failed = True
        # Check the actual index object even when the working file has changed.
        if oid not in sizes:
            raise ValueError("Missing index object")
        n = sizes[oid]
        if n >= 10 * 2**20:
            print(
                label,
                "BLOCK" if n > 100 * 2**20 else "WARN" if n > 50 * 2**20 else "Review",
                n,
                repr(path),
            )
            failed |= n > 100 * 2**20
    for path in git(
        "ls-files", "--others", "--exclude-standard", "--directory", "-z"
    ).split("\0"):
        if path and (ROOT / path / ".git").exists():
            print("Review nested checkout", repr(path))
            failed = True
    folder = ROOT / "release"
    if folder.is_dir():
        print(
            "Local release bytes",
            sum(
                p.stat().st_size
                for p in folder.rglob("*")
                if p.is_file() and not p.is_symlink()
            ),
        )
    print(
        "Review staged changes and keep private files outside Git."
        if failed
        else "Inspect the staged diff before committing. Path checks cannot certify secrets."
    )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
