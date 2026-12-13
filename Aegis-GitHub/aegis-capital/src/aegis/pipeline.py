import json
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
from docx import Document
from filelock import FileLock
from openpyxl import load_workbook

from .agents import review
from .contracts import Settings
from .finance import analyze, simulate
from .providers import fixtures
from .report import quarterly, report, workbook
from .warehouse import digest, init, load, marts


def validate(folder: Path):
    manifest = json.loads((folder / "manifest.json").read_text())
    files = {p.name for p in folder.iterdir() if p.name != "manifest.json"}
    if (
        not files
        or files != set(manifest["files"])
        or any(p.is_symlink() for p in folder.iterdir())
    ):
        raise ValueError("artifact inventory changed")
    for name, checksum in manifest["files"].items():
        if digest((folder / name).read_bytes()) != checksum:
            raise ValueError("artifact changed")


def run(root: Path, args):
    data = root / "data"
    data.mkdir(exist_ok=True)
    with (
        FileLock(str(data / "writer.lock"), timeout=10),
        duckdb.connect(str(data / "catalog.duckdb")) as db,
    ):
        init(db)
        if args.command == "init-db":
            return
        settings = Settings(cutoff=pd.Timestamp(args.as_of))
        if settings.cutoff != pd.Timestamp("2025-03-31T23:59:59Z"):
            raise ValueError("demo requires fixed Q1 cutoff")
        sid = load(db, data, fixtures())
        code = b"".join(
            f.read_bytes() for f in sorted(Path(__file__).parent.glob("*.py"))
        )
        key = digest(code + sid.encode() + settings.model_dump_json().encode())[:16]
        output = root / "outputs/draft/2025/Q1" / key
        if output.exists():
            validate(output)
            print(output)
            return
        ids, prices, facts, macro = marts(db, sid, settings)
        frame = analyze(ids, prices, facts, settings)
        db.register("metrics", frame)
        db.execute(
            "create or replace table gold_current as select *, ? as snapshot from metrics",
            [sid],
        )
        frame = db.execute(
            "select * exclude(snapshot) from gold_current order by security"
        ).df()
        gold = data / "gold" / key
        gold.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(gold / "metrics.parquet", index=False)
        claims, ledger, tasks = review(frame, sid, settings, data / "tasks.sqlite", key)
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as temp:
            stage = Path(temp)
            for name, items in [
                ("research_claims", claims),
                ("evidence", ledger.values()),
            ]:
                (stage / (name + ".jsonl")).write_text(
                    "".join(x.model_dump_json() + "\n" for x in items), encoding="utf8"
                )
            quarterly(stage / "ACI_Quarterly_2025_Q1.xlsx", prices, frame, sid)
            fills = simulate(prices, pd.Timestamp("2025-03-27T23:00Z"))
            fills.to_json(
                stage / "SYNTHETIC_execution_test.json",
                orient="records",
                date_format="iso",
            )
            excel = stage / "ACI_Market_Intelligence_20250331.xlsx"
            workbook(excel, frame, prices, facts, macro, tasks, sid, settings)
            book = load_workbook(excel, data_only=True)
            for i, row in enumerate(frame.itertuples(index=False, name=None), 5):
                for j, expected in enumerate(row, 1):
                    value = book["Universe_Screener"].cell(i, j).value
                    if isinstance(expected, float):
                        if abs(value - expected) > 1e-8:
                            raise ValueError("metric mismatch")
                    elif value != expected:
                        raise ValueError("identifier mismatch")
            if not book["Executive_Dashboard"]._charts:
                raise ValueError("missing chart")
            doc = stage / "ACI_Quarterly_Investment_Outlook_2025_Q1.docx"
            report(doc, frame, claims, sid)
            if len(Document(doc).tables[0].rows) != 6:
                raise ValueError("coverage mismatch")
            for r in frame.itertuples():
                report(
                    stage / (r.security + ".docx"),
                    frame[frame.security == r.security],
                    claims,
                    sid,
                )
            manifest = {
                "snapshot": sid,
                "run": key,
                "settings": settings.model_dump(mode="json"),
                "status": "DRAFT_ONLY",
                "risk": "BLOCKED",
                "source": "SYNTHETIC",
                "cost_usd": 0,
                "rows": len(prices),
                "files": {p.name: digest(p.read_bytes()) for p in stage.iterdir()},
            }
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2))
            validate(stage)
            stage.rename(output)
        print(output)
