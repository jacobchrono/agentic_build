import argparse
import shutil
import sys
from pathlib import Path


def main():
    if sys.argv[1:2] == ["lab"]:
        from .lab import main as lab_main

        return lab_main(sys.argv[2:])

    if sys.argv[1:2] == ["value"]:
        from .valuation_cli import main as valuation_main

        return valuation_main(sys.argv[2:])
    if sys.argv[1:2] == ["finnhub"]:
        from .finnhub import main as finnhub_main

        return finnhub_main(sys.argv[2:])

    import duckdb

    p = argparse.ArgumentParser(
        description="Aegis | local research and public filing data",
        epilog="Private market data: aegis finnhub --help. Valuation: aegis value --help",
    )
    p.add_argument("command", choices=["doctor", "demo", "init-db", "public-snapshot"])
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument(
        "--online", action="store_true", help="Fetch SEC and US Treasury public data"
    )
    mode.add_argument(
        "--manifest",
        type=Path,
        help="Rebuild a public snapshot from local source hashes",
    )
    p.add_argument("--output", type=Path, help="Destination JSON for public-snapshot")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--as-of")
    a = p.parse_args()
    if a.command == "public-snapshot":
        from datetime import UTC, datetime

        from .public_data import export
        from .public_sources import collect, endpoints

        if a.dry_run:
            print({"urls": endpoints(datetime.now(UTC).year), "cost": 0})
            return
        if not (a.online or a.manifest) or a.as_of:
            p.error(
                "public-snapshot requires --online or --manifest and uses the source capture time"
            )
        dest = a.output or Path("outputs/public/snapshot.json")
        if dest.suffix != ".json":
            p.error("Specify a .json output")
        manifest = a.manifest or collect(Path("data/public"))
        print(manifest)
        export(manifest, dest)
        return
    if a.online or a.manifest or a.output:
        p.error("Live sources and --output are only available for public-snapshot")
    a.as_of = a.as_of or "2025-03-31T23:59:59Z"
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
