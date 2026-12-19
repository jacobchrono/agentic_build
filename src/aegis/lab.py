"""Run with python -m aegis.lab. Local synthetic data only."""

import argparse
import json
import math
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

import duckdb
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from filelock import FileLock

from . import OFFLINE, finance, warehouse
from .contracts import Settings
from .lab_data import annual, frames, generate
from .lab_models import bond, describe, model, scenarios

FAULTS = [
    "Clean",
    "Missing revenue",
    "Duplicate filing",
    "Future filing",
    "Balance mismatch",
    "Missing price",
    "Currency",
    "Schema",
    "Stale filing",
    "Outlier",
    "Missing shares",
    "Provider timeout",
    "Short history",
]


def stamp():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def records(df):
    return json.loads(
        df.to_json(orient="records", date_format="iso", double_precision=10)
    )


def inject(f, p, key, fault):
    i = f.index[f.security == key][-1]
    j = p.index[p.security == key][-1]
    if fault == 1:
        f.loc[i, "revenue"] = float("nan")
    if fault == 2:
        f.loc[len(f)] = f.loc[i]
    if fault == 3:
        f.loc[i, "available_at"] += pd.Timedelta(days=365)
    if fault == 4:
        f.loc[i, "assets"] += 50
    if fault == 5:
        p.loc[j, "close"] = float("nan")
    if fault == 6:
        f.loc[i, "currency"] = "???"
    if fault == 7:
        f.loc[i, "schema"] = "v2"
    if fault == 8:
        f = f.drop(index=i)
    if fault == 9:
        f.loc[i, "revenue"] *= 100
    if fault == 10:
        f.loc[i, "shares"] = 0
    if fault == 11:
        f = f.drop(index=f.index[f.security == key])
    if fault == 12:
        f = f.drop(index=f.index[f.security == key][0])
    return f, p


def check(x, p, end):
    if x.empty:
        return "Provider timeout · no statements returned"
    if x.period.duplicated().any():
        return "Duplicate filing"
    if x.period.max() < end - pd.Timedelta(days=140):
        return "Stale filing"
    if len(x) != 20:
        return "Short history"
    if (x.available_at > end).any():
        return "Future filing"
    if x.revenue.isna().any():
        return "Missing revenue"
    if (x.shares <= 0).any():
        return "Missing shares"
    if (x.currency != "USD").any():
        return "Currency"
    if "schema" in x and x.schema.notna().any():
        return "Schema"
    if p.close.isna().any():
        return "Missing price"
    if x.revenue.pct_change().abs().max() > 3:
        return "Outlier"
    if (x.assets - x.liabilities - x.equity).abs().max() > 0.001:
        return "Balance mismatch"
    if (x.cash - x.opening - x.ocf - x.investing - x.financing).abs().max() > 0.001:
        return "Cash flow mismatch"


class Lab:
    def __init__(self, root, seed=42, asof="2025-03-31"):
        self.root = root
        self.seed = seed
        self.asof = asof
        date = pd.Timestamp(asof)
        if not pd.Timestamp(date.year, 2, 14) <= date < pd.Timestamp(date.year, 5, 15):
            raise ValueError(
                "Use a calendar Q4 filing cutoff from February 14 through May 14"
            )
        self.lock = Lock()
        self.events = []
        self.history = []
        self.data = None
        self.running = False

    def run(self, key="LAB-01", fault=0):
        if not self.lock.acquire(False):
            raise ValueError("Pipeline busy")
        self.running = True
        self.data = None
        self.events = []
        run = uuid.uuid4().hex[:10]

        def start(stage, n):
            nonlocal t
            t = time.monotonic()
            self.events.append(
                {"stage": stage, "start": stamp(), "received": n, "status": "Running"}
            )

        def finish(n, rejected=0, detail=""):
            self.events[-1].update(
                end=stamp(),
                ms=round(1000 * (time.monotonic() - t), 1),
                output=n,
                rejected=rejected,
                status="Warning" if rejected else "Completed",
                detail=detail,
            )

        t = 0
        try:
            start("Generate · issuers → observations", 30)
            end = pd.Timestamp(self.asof, tz="UTC") + pd.Timedelta(
                hours=23, minutes=59, seconds=59
            )
            settings = Settings(cutoff=end)
            f, p, m = generate(self.seed, self.asof)
            keys = dict(zip(f.security, f.name))
            f, p = inject(f, p, key, fault)
            finish(
                len(f) + len(p) + len(m),
                detail=f"{len(f)} filings · {len(p)} prices · {len(m)} sessions",
            )
            start("Validate · issuer batches", len(keys))
            errors = {}
            for k in keys:
                error = check(f[f.security == k], p[p.security == k], end)
                if error:
                    errors[k] = error
            finish(
                len(keys) - len(errors),
                len(errors),
                str(errors)
                if errors
                else "USD · availability · reconciliation · completeness",
            )
            start("Normalize · statements", len(f))
            clean = f[~f.security.isin(errors)].drop(columns="schema", errors="ignore")
            tables = frames(clean, p[~p.security.isin(errors)], m)
            finish(len(clean), len(f) - len(clean), "Excluded entire affected history")
            start("Warehouse · table rows", sum(map(len, tables.values())))
            with duckdb.connect(str(self.root / "catalog.duckdb")) as db:
                sid = warehouse.load(db, self.root, tables)
                ids, prices, facts, macro = warehouse.marts(db, sid, settings)
            finish(
                sum(map(len, [ids, prices, facts, macro])),
                detail="As-of marts excluding membership · silver/" + sid,
            )
            start("Analyze · trailing cash flow", len(ids))
            eligible = (
                (facts.ocf - facts.capex)
                .groupby(facts.issuer)
                .tail(4)
                .groupby(facts.issuer)
                .sum()
            )
            ranked = finance.analyze(
                ids[ids.issuer.isin(eligible[eligible > 0].index)],
                prices,
                facts,
                settings,
            )
            finish(
                len(ranked),
                len(ids) - len(ranked),
                "Aegis constant-growth screen requires positive trailing FCF",
            )
            start("Forecast · issuer → scenarios", len(ids))
            # Use warehouse facts as the authority for all normalized fields.
            extra = clean.drop(columns=facts.columns.difference(["issuer", "period"]))
            joined = facts.merge(extra, on=["issuer", "period"], validate="one_to_one")
            a = annual(
                joined.sort_values(["security", "period"]).reset_index(drop=True)
            )
            details = {}
            bonds = []
            for k in ids.security:
                x = a[a.security == k]
                last = x.iloc[-1]
                d = describe(x, prices[prices.security == k], m)
                models = scenarios(last, d, m.long.iloc[-1])
                d["fair"] = models["Base"]["bridge"]["fair"]
                details[k] = (last, d, models)
                bonds.extend(
                    bond(d, end, m.long.iloc[-1], m.spread.iloc[-1], y) for y in (3, 7)
                )
            finish(3 * len(details), detail="Five explicit years per scenario")
            start("Research · offline briefs", len(details))
            briefs = {
                k: {name: brief(d, v) for name, v in models.items()}
                for k, (_, d, models) in details.items()
            }
            finish(len(briefs))
            self.data = {
                "run": run,
                "snapshot": sid,
                "keys": keys,
                "errors": errors,
                "raw": f,
                "prices": p,
                "macro": m,
                "annual": a,
                "clean": clean,
                "normalized": facts,
                "screen": ranked,
                "details": details,
                "bonds": bonds,
                "briefs": briefs,
                "key": key,
                "fault": fault,
            }
        except Exception as exc:
            self.events[-1].update(
                status="Failed", detail=type(exc).__name__, end=stamp()
            )
            raise
        finally:
            self.history.append(
                {
                    "run": run,
                    "time": stamp(),
                    "status": (
                        "Quarantined"
                        if self.data and self.data["errors"]
                        else self.events[-1]["status"]
                    ),
                    "fault": FAULTS[fault],
                    "issuer": key,
                    "events": self.events,
                }
            )
            self.running = False
            self.lock.release()


def brief(d, v):
    b = v["bridge"]
    result = (
        "No positive residual value or sustainable terminal cash flow"
        if b["fair"] is None
        else f"DCF {b['fair']:.2f} vs market {d['price']:.2f} ({b['upside_pct']:+.1f}%)"
    )
    return f"SYNTHETIC · Offline template · {d['security']} / {d['name']} | Latest annual sales USD {d['revenue']:,.1f}m ({d['growth']:+.1%} YoY), EBITDA margin {d['margin']:.1%}. {result}. Growth {v['inputs']['growth']:.2f}%, margin {v['inputs']['margin']:.2f}%, WACC {v['inputs']['wacc']:.2f}%. Higher margins support cash flow. Higher financing costs reduce value. Net debt USD {d['net_debt']:,.1f}m. Review terminal sensitivity and funding needs. Source: annual statements → operating forecast → discounted FCFF. No independent review."


def app_for(lab, port):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = f"127.0.0.1:{port}"
        if (
            request.headers.get("host") != host
            or request.method == "POST"
            and (
                request.headers.get("origin") != "http://" + host
                or request.headers.get("content-type") != "application/json"
            )
        ):
            return HTMLResponse("Local access only", 403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/favicon.ico")
    def icon():
        return HTMLResponse(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<rect width="32" height="32" rx="6" fill="#096d62"/>'
            '<path d="M7 25L16 6L25 25M11 19H21" stroke="white" stroke-width="3" fill="none"/></svg>',
            media_type="image/svg+xml",
        )

    @app.get("/")
    def index():
        return HTMLResponse(
            Path(__file__).with_name("lab.html").read_text(encoding="utf8")
        )

    @app.get("/status")
    def status():
        return {
            "events": lab.events,
            "running": lab.running,
            "history": lab.history[-20:],
            "faults": FAULTS,
        }

    @app.post("/run")
    def run(key: str = "LAB-01", fault: int = 0):
        if not 0 <= fault < len(FAULTS) or key not in [
            f"LAB-{i:02}" for i in range(1, 31)
        ]:
            raise HTTPException(400)
        try:
            lab.run(key, fault)
        except ValueError as e:
            raise HTTPException(409, str(e))
        return lab.data["run"]

    @app.get("/data")
    def data(key: str = "LAB-01", shock: int = 0):
        s = lab.data
        if not s or key not in s["keys"] or abs(shock) > 500:
            raise HTTPException(409)
        out = {k: s[k] for k in ("keys", "snapshot", "run", "errors", "fault")}
        out.update(
            asof=lab.asof,
            seed=lab.seed,
            counts={
                k: len(s[k])
                for k in (
                    "raw",
                    "clean",
                    "annual",
                    "prices",
                    "screen",
                    "bonds",
                    "briefs",
                )
            },
            universe=[v[1] for v in s["details"].values()],
            macro=records(s["macro"]),
            bonds=[
                bond(
                    v[1],
                    pd.Timestamp(lab.asof),
                    s["macro"].long.iloc[-1],
                    s["macro"].spread.iloc[-1],
                    y,
                    shock,
                )
                for v in s["details"].values()
                for y in (3, 7)
            ],
        )
        for k in ("raw", "prices", "clean", "annual", "screen"):
            frame = s[k]
            out[k] = records(frame[frame.security == key])
        if key in s["details"]:
            last, _d, models = s["details"][key]
            out.update(
                models=models,
                brief=s["briefs"][key],
                normalized=records(
                    s["normalized"][s["normalized"].issuer == last.issuer]
                ),
            )
        return out

    @app.post("/model")
    def calculate(key: str, run: str, inputs: dict[str, float]):
        s = lab.data
        if not s or s["run"] != run or key not in s["details"]:
            raise HTTPException(409, "Refresh the current run")
        last, d, models = s["details"][key]
        u = models["Base"]["inputs"].copy()
        if inputs.keys() - u.keys() or any(
            not math.isfinite(x) or abs(x) > 100000 for x in inputs.values()
        ):
            raise HTTPException(400, "Invalid assumptions")
        u.update(inputs)
        try:
            v = model(last, d, u)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"result": v, "brief": brief(d, v)}

    return app


def main(argv=None):
    import uvicorn

    if not OFFLINE:
        raise SystemExit("Set AEGIS_NETWORK=offline")
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--asof", default="2025-03-31")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args(argv)
    root = Path(tempfile.gettempdir()) / "aegis-synthetic-lab-v1"
    if root.is_symlink() or root.is_junction():
        raise SystemExit("Invalid demo folder")
    root.mkdir(exist_ok=True)
    with FileLock(str(root / "lab.lock"), timeout=0):
        lab = Lab(root, args.seed, args.asof)
        lab.run()
        print(root, lab.data["snapshot"], flush=True)
        if not args.validate:
            uvicorn.run(app_for(lab, args.port), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
