"""Checkout assets and private storage are independent of the working directory."""

import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
SNAPSHOT = PROJECT / "docs" / "snapshot.json"


def outside_project(path: Path):
    if (path.is_symlink() or path.is_junction()
            or path.resolve().is_relative_to(PROJECT)
            or PROJECT.is_relative_to(path.resolve())):
        raise ValueError("Choose an independent private folder outside the project")


def private_home():
    configured = os.getenv("AEGIS_HOME")
    home = Path(configured) if configured else Path.home() / ".aegis-offline"
    if not home.is_absolute():
        raise ValueError("AEGIS_HOME must be absolute")
    outside_project(home)
    override = os.getenv("AEGIS_STATE")
    if override and Path(override).resolve() != (home / "data").resolve():
        raise ValueError("Conflicting AEGIS_STATE. Check existing storage.")
    if not configured and any((PROJECT / name).exists() for name in ("data", "outputs", "state")):
        raise ValueError("Legacy state found. Review storage and set AEGIS_HOME explicitly.")
    return home
