"""Optional developer drill with local Chromium. Run only on a disposable demo home."""

import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(base, token):
    auth = ("operator", token)
    with httpx.Client(base_url=base, trust_env=False) as c:
        assert c.get("/library").status_code == 401
        assert c.get("/market/snapshot.json").status_code == 401
        state = c.get("/api/status", auth=auth).json()
        runs = c.get("/api/runs", auth=auth).json()["runs"]
        assert (
            len(runs) == 1
            and runs[0]["provider"] == "mock"
            and runs[0]["state"] == "draft"
        )
        print("Mock draft found. Paused", all(state["paused"].values()), flush=True)
    external = []
    errors = []

    def guard(route):
        if not route.request.url.startswith(base + "/"):
            external.append(route.request.resource_type)
            return route.abort()
        return route.continue_()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=shutil.which("chromium"),
            args=[
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-sync",
                "--no-proxy-server",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
            ],
        )
        ctx = browser.new_context(
            http_credentials={
                "username": "operator",
                "password": token,
                "origin": base,
            },
            service_workers="block",
        )
        ctx.route("**/*", guard)
        page = ctx.new_page()
        page.set_default_timeout(9000)
        page.on("websocket", lambda _: external.append("websocket"))
        page.on("pageerror", lambda _: errors.append("page error"))
        for width in [1440, 390]:
            page.set_viewport_size({"width": width, "height": 920})
            page.goto(base + "/library")
            assert page.locator("tbody tr").count() == 56
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.click('a[href="/library?symbol=AAPL"]')
            assert "ttm_capex" in page.locator("body").inner_text()
            page.goto(base + "/market/")
            page.locator("#bonds").wait_for()
            assert page.locator("#company option").count() == 56
            assert (
                page.locator("#stock").is_disabled()
                and page.locator("#news").is_disabled()
            )
            page.select_option("#company", "IBM")
            assert "Company bonds" in page.locator("#bonds").inner_text()
            page.click('nav [href="#financials"]')
            page.locator("table").first.wait_for()
            page.click('nav [href="#treasury"]')
            page.locator(".tenorPanel").wait_for()
            page.goto(base + "/draft")
            assert page.locator("#picker option").count() == 56
            page.goto(base + "/")
            page.locator(
                "#content .card, #content .panel, #content h2"
            ).first.wait_for()
            if width > 600:
                for name in ("archive", "evidence", "committee", "workflow"):
                    page.click(f'nav [data-view="{name}"]')
                    assert page.locator("h1").inner_text()
            print("Authenticated views passed", width, flush=True)
        browser.close()
    assert not errors and not external, (errors, external)
    print("Zero external browser requests or page errors", flush=True)


def main():
    home = Path(os.environ["AEGIS_HOME"]).resolve()
    if not (home / "data/operations.sqlite").is_file():
        raise SystemExit("Prepare isolated mock record first")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_hex(32)
    env = {
        **os.environ,
        "AEGIS_HOME": str(home),
        "AEGIS_OPS_TOKEN": token,
        "AEGIS_PORT": str(port),
    }
    command = [sys.executable, "-I", str(ROOT / "offline.py")]
    base = f"http://127.0.0.1:{port}"
    process = subprocess.Popen([*command, "start"], env=env)
    try:
        with httpx.Client(trust_env=False) as c:
            for _ in range(300):
                if process.poll() is not None:
                    raise RuntimeError("Server exited early")
                try:
                    if c.get(base + "/health").status_code == 200:
                        break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Server startup timeout")
        exercise(base, token)
    finally:
        if process.poll() is None:
            subprocess.run([*command, "stop"], env=env, check=True, timeout=30)
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
        assert process.returncode == 0


if __name__ == "__main__":
    main()
