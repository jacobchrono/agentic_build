"""Read-only private Operations Center. Approval is deliberately not an HTTP route."""

import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic

from .console import INVALID, Overview, approval, inspect_run, offline
from .evidence import review_issues
from .library import install
from .maintenance import status

UI = Path(__file__).with_name("ui")


def application(db):
    token = os.getenv("AEGIS_OPS_TOKEN", "")
    if len(token.strip()) < 32:
        raise PermissionError(
            "Set a private operations password of at least 32 characters"
        )

    @asynccontextmanager
    async def lifespan(app):
        with closing(sqlite3.connect(db.path, check_same_thread=False)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only=ON")
            app.state.snapshot = (Overview(), conn)
            try:
                yield
            finally:
                del app.state.snapshot

    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)
    basic = HTTPBasic(auto_error=False)

    @app.middleware("http")
    async def guard(req: Request, call_next):
        if req.url.path != "/health":
            try:
                cred = await basic(req)
            except HTTPException:
                cred = None
            if (
                not cred
                or cred.username != "operator"
                or not secrets.compare_digest(cred.password.encode(), token.encode())
            ):
                return Response(
                    status_code=401, headers={"WWW-Authenticate": 'Basic realm="Aegis"'}
                )
        response = await call_next(req)
        response.headers.update(
            {
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; frame-src 'none'; form-action 'none'",
                "X-DNS-Prefetch-Control": "off",
                "Referrer-Policy": "no-referrer",
            }
        )
        if req.url.path in {"/reader","/draft"}:
            # Standalone saved reader has its own restrictive CSP and inline selector.
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
            )
        return response

    install(app,db)

    @app.get("/health")
    def health():
        with db.transaction(False) as conn:
            conn.execute("SELECT 1 FROM tasks LIMIT 1")
        return {"status": "ok"}

    @app.get("/api/status")
    def operational_status():
        return status(db)

    @app.get("/")
    def index():
        return FileResponse(UI / "index.html")

    @app.get("/assets/{asset}")
    def asset(asset: str):
        if asset not in {"app.js", "style.css"}:
            raise HTTPException(404)
        return FileResponse(UI / asset)

    reader = db.path.parent / "reader.html"

    @app.get("/reader")
    def feed():
        if not reader.is_file() or reader.is_symlink():
            raise HTTPException(404)
        return FileResponse(reader)

    @app.get("/api/runs")
    def history():
        return {
            "runs": db.history(),
            "reader": reader.is_file() and not reader.is_symlink(),
        }

    @app.get("/api/overview")
    def overview():
        limit = os.getenv("AEGIS_MONTH_LIMIT", "")
        cap = (
            int(limit)
            if limit.isascii() and limit.isdigit() and len(limit) <= 18
            else None
        )
        if hasattr(app.state, "snapshot"):
            cache, conn = app.state.snapshot
            data = cache.read(conn, cap)
        else:
            with db.transaction(False) as conn:
                data = Overview().read(conn, cap)
        return {**data, "reader": reader.is_file() and not reader.is_symlink()}

    def checked(run, *, inspect=False):
        try:
            data = db.detail(run)
        except KeyError:
            raise HTTPException(404) from None
        except INVALID:
            raise HTTPException(409, "Evidence integrity error") from None
        try:
            if inspect:
                return inspect_run(data)
            data["review_issues"] = (
                review_issues(data["artifact"], data["evidence"])
                if data["artifact"]
                else []
            )
            if data["artifact"] and any(not u["settled"] for u in data["usage"]):
                data["review_issues"].append("Unsettled model usage")
            return data
        except INVALID:
            raise HTTPException(409, "Incomplete research record") from None

    @app.get("/api/runs/{run}/inspection")
    def inspection(run: str):
        return checked(run, inspect=True)

    @app.get("/api/runs/{run}")
    def detail(run: str):
        return checked(run)

    @app.get("/api/runs/{run}/report")
    def report(run: str):
        from .report import printable

        data = checked(run)
        if not data["artifact"]:
            raise HTTPException(404)
        if data["state"] == "reviewed" and not approval(data):
            raise HTTPException(409, "Unable to verify approval")
        try:
            body = printable(data)
            if offline(data):
                body = "OFFLINE DEMONSTRATION · Synthetic test inputs\n" + body
        except INVALID:
            raise HTTPException(409, "Unable to verify draft") from None
        return Response(
            body,
            media_type="text/plain",
            headers={
                "Content-Disposition": 'attachment; filename="aegis-private-report.txt"'
            },
        )

    @app.get("/api/runs/{run}/trace")
    def download(run: str):
        return JSONResponse(
            checked(run),
            headers={"Content-Disposition": 'attachment; filename="aegis-trace.json"'},
        )

    return app
