"""Cold private recovery around the existing SQLite online backup."""

import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from filelock import FileLock

from .maintenance import backup, checksum, restore
from .store import Store, encode, private_path

DIRECTORIES = (
    "data/bronze",
    "data/silver",
    "data/gold",
    "data/quarantine",
    "data/expanded",
    "data/valuations",
    "data/public",
    "data/reports",
    "inputs",
    "outputs",
)
FILES = ("data/catalog.duckdb", "data/tasks.sqlite")
TYPES = {
    ".csv",
    ".json",
    ".gz",
    ".jsonl",
    ".parquet",
    ".ref",
    ".docx",
    ".xlsx",
    ".ods",
    ".odt",
    ".html",
    ".pdf",
    ".md",
    ".txt",
    ".xml",
}


def models(home):
    paths = set((home / "models").glob("*.gguf"))
    if os.getenv("AEGIS_GGUF"):
        paths.add(Path(os.environ["AEGIS_GGUF"]).absolute())
    return [
        {"file": p.name, "size": p.stat().st_size, "sha256": checksum(p)}
        for p in sorted(paths)
        if p.is_file() and not p.is_symlink() and p.suffix.lower() == ".gguf"
    ]


def safe_name(name):
    path = Path(name)
    return name in FILES or (
        any(name.startswith(prefix + "/") for prefix in DIRECTORIES)
        and not path.is_absolute()
        and path.as_posix() == name
        and "\\" not in name
        and ":" not in name
        and all(not p.startswith(".") for p in path.parts)
        and (
            path.suffix.lower() in TYPES
            or ("quarantine" in path.parts and not path.suffix)
        )
        and not any(
            s in path.name.lower()
            for s in ("credential", "secret", "password", "token", "api_key")
        )
    )


def files(home):
    for key in (*FILES, *DIRECTORIES):
        path = home / key
        if path.is_symlink() or path.is_junction():
            raise ValueError("Linked private content")
        if not path.exists():
            continue
        for item in [path] if key in FILES else path.rglob("*"):
            if item.is_symlink() or item.is_junction() or (
                item.is_file() and item.stat().st_nlink > 1
            ):
                raise ValueError("Linked private content")
            if item.is_dir() or item.name.endswith(".lock") or item.name == ".lock":
                continue
            name = item.relative_to(home).as_posix()
            if not safe_name(name) or not item.is_file():
                raise ValueError("Review unsupported private file before backup")
            yield name, item


def check_databases(home):
    path = home / "data/catalog.duckdb"
    if path.exists():
        import duckdb

        with duckdb.connect(
            str(path), read_only=True, config={"enable_external_access": "false"}
        ) as con:
            con.execute("SHOW TABLES").fetchall()
    tasks = home / "data/tasks.sqlite"
    if tasks.exists():
        with closing(
            sqlite3.connect(tasks.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        ) as con:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Invalid task database")


def separate(source, dest):
    for path in (source, dest):
        private_path(path)
        if path.is_symlink() or path.is_junction():
            raise ValueError("Linked root")
    if dest.exists() or dest.resolve().is_relative_to(source.resolve()):
        raise ValueError("Choose a new independent private directory")
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)


def save(home, dest, *, authorized=False):
    if not authorized:
        raise PermissionError("Confirm retention and backup rights")
    separate(home, dest)
    root = home / "data"
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Private data root required")
    with (
        FileLock(str(root / "writer.lock"), timeout=0),
        TemporaryDirectory(dir=dest.parent) as tmp,
    ):
        if any(
            (root / name).exists()
            for name in (
                "catalog.duckdb.wal",
                "tasks.sqlite-wal",
                "tasks.sqlite-journal",
            )
        ):
            raise ValueError("Stop writers and checkpoint first")
        stage = Path(tmp) / "recovery"
        ledger = backup(Store(root / "operations.sqlite"), stage / "ledger")
        inventory = {}
        for name, item in files(home):
            out = stage / "content" / name
            out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            before = checksum(item)
            shutil.copyfile(item, out)
            out.chmod(0o600)
            if checksum(out) != before or checksum(item) != before:
                raise ValueError("Data changed during backup")
            inventory[name] = before
        check_databases(stage / "content")
        record = {
            "version": 1,
            "ledger": ledger,
            "files": inventory,
            "models": models(home),
        }
        (stage / "inventory.json").write_text(encode(record), encoding="utf-8")
        os.rename(stage, dest)
    return {
        "runs": ledger["runs"],
        "additional_files": len(inventory),
        "inventory_sha256": checksum(dest / "inventory.json"),
    }


def recover(source, dest):
    separate(source, dest)
    if any(p.is_symlink() or p.is_junction() for p in source.rglob("*")):
        raise ValueError("Linked archive entry")
    record = json.loads((source / "inventory.json").read_bytes())
    ledger = source / "ledger"
    if record["version"] != 1 or record["ledger"] != json.loads(
        (ledger / "manifest.json").read_bytes()
    ):
        raise ValueError("Invalid ledger inventory")
    with TemporaryDirectory(dir=dest.parent) as tmp:
        home = Path(tmp) / "home"
        result = restore(ledger, home / "data")
        inventory = record["files"]
        if set(inventory) != {name for name, _ in files(source / "content")}:
            raise ValueError("Incomplete backup inventory")
        for name, sha in inventory.items():
            if not safe_name(name):
                raise ValueError("Unsafe recovery path")
            out = home / name
            out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            shutil.copyfile(source / "content" / name, out)
            out.chmod(0o600)
            if checksum(out) != sha:
                raise ValueError("Changed private artifact")
        check_databases(home)
        (home / "expected-models.json").write_text(
            encode(record["models"]), encoding="utf-8"
        )
        os.rename(home, dest)
    return {
        **result,
        "additional_files": len(inventory),
        "models_to_verify": len(record["models"]),
    }
