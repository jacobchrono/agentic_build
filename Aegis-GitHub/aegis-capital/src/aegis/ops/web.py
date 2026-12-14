"""Read-only private Operations Center. Approval is deliberately not an HTTP route."""

import os
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic

from .evidence import review_issues

UI = Path(__file__).with_name("ui")


def application(db):
    preview = os.getenv("AEGIS_OWNER_PREVIEW") == "1"
    token = os.getenv("AEGIS_OPS_TOKEN", "")
    if not preview and len(token) < 32:
        raise PermissionError(
            "Set a private operations password of at least 32 characters"
        )
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    basic = HTTPBasic(auto_error=False)

    @app.middleware("http")
    async def guard(req: Request, call_next):
        if not preview and req.url.path != "/health":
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
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; form-action 'none'",
                "Referrer-Policy": "no-referrer",
            }
        )
        if req.url.path == "/reader":
            # Standalone saved reader has its own restrictive CSP and inline selector.
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
            )
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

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

    def checked(run):
        try:
            data = db.detail(run)
        except KeyError:
            raise HTTPException(404) from None
        except ValueError:
            raise HTTPException(409, "Evidence integrity error") from None
        data["review_issues"] = (
            review_issues(data["artifact"], data["evidence"])
            if data["artifact"]
            else []
        )
        if data["artifact"] and any(not u["settled"] for u in data["usage"]):
            data["review_issues"].append("Unsettled model usage")
        return data

    @app.get("/api/runs/{run}")
    def detail(run: str):
        return checked(run)

    @app.get("/api/runs/{run}/report")
    def report(run: str):
        from .report import printable

        data = checked(run)
        if not data["artifact"]:
            raise HTTPException(404)
        try:
            body = printable(data)
        except (KeyError, IndexError, ValueError, TypeError):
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
