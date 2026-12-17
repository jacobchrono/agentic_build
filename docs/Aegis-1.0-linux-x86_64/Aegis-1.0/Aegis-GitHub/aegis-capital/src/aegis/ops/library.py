"""Authenticated local views over an allowlist of the existing financial assets."""

import json
import re
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..public_sources import ISSUERS
from .evidence import SNAPSHOT, packet
from .inventory import coverage
from .store import digest

ASSETS = {"app.js", "style.css", "mark.svg", "snapshot.json", "bonds.json"}


def install(app, store):
    root = store.path.parent
    ui = Path(__file__).with_name("ui")
    template = Environment(
        loader=FileSystemLoader(ui), autoescape=True, undefined=StrictUndefined
    ).get_template("library.html")

    @app.get("/market/")
    def dashboard():
        text = SNAPSHOT.with_name("index.html").read_text(encoding="utf-8")
        return HTMLResponse(
            text.replace(
                '<div id="stamp">',
                '<a href="/library">Private workspace</a><div id="stamp">',
            )
        )

    @app.get("/market/{asset}")
    def asset_file(asset: str):
        if asset not in ASSETS:
            raise HTTPException(404)
        path = SNAPSHOT.with_name(asset)
        if path.is_symlink() or not path.is_file():
            raise HTTPException(404)
        if asset == "app.js":
            # The Pages build remains intact. Never serve its third-party frame here.
            text = path.read_text(encoding="utf-8").replace(
                "if (el) el.onclick = () => toggleWidget(kind);",
                'if (el) { el.disabled = true; el.textContent += " · unavailable offline"; }',
            )
            return Response(text, media_type="text/javascript")
        return FileResponse(path)

    @app.get("/api/coverage")
    def inventory():
        return coverage(root)

    @app.get("/library")
    def library(symbol: str | None = None, saved: str | None = None):
        from ..valuation import Inputs, value

        result = None
        folder = root / "valuations"
        if folder.is_symlink():
            raise HTTPException(409)
        reports = {
            p.name: p
            for p in folder.glob("*.json")
            if p.is_file()
            and not p.is_symlink()
            and re.fullmatch(r"[A-Z0-9.-]+-[0-9a-f]{64}[.]json", p.name)
        }
        if saved:
            if saved not in reports:
                raise HTTPException(404)
            result = json.loads(reports[saved].read_bytes())
            if not saved.endswith("-" + digest(result) + ".json"):
                raise HTTPException(409, "Artifact digest mismatch")
        elif symbol:
            if symbol not in ISSUERS:
                raise HTTPException(404)
            p = packet(symbol)
            result = value(
                p,
                Inputs(
                    symbol=symbol,
                    cutoff=datetime.fromisoformat(p["as_of"]),
                    evidence="Frozen statement snapshot only",
                ),
            )
        return HTMLResponse(
            template.render(data=coverage(root), result=result, saved=sorted(reports))
        )

    @app.get("/draft")
    def draft():
        from datetime import UTC
        from hashlib import sha256

        from ..research import render

        raw = SNAPSHOT.read_bytes()
        return HTMLResponse(
            render(
                json.loads(raw),
                {},
                {},
                datetime.now(UTC).isoformat(),
                sha256(raw).hexdigest(),
            )
        )
