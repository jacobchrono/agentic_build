import argparse
import shutil
from pathlib import Path

import duckdb


def main():
    p = argparse.ArgumentParser(description="Aegis | internal synthetic research")
    p.add_argument("command", choices=["doctor", "demo", "init-db"])
    p.add_argument("--offline", action="store_true", default=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--as-of", default="2025-03-31T23:59:59Z")
    a = p.parse_args()
    if a.command == "doctor" or a.dry_run:
        print(
            {
                "duckdb": duckdb.__version__,
                "free": shutil.disk_usage(".").free,
                "source": "SYNTHETIC",
                "cost": 0,
            }
        )
        return
    from .pipeline import run

    run(Path.cwd(), a)
