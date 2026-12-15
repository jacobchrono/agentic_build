"""Optional local browser checks. Requires Playwright for Python and Chromium."""

import json
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[3] / "docs"


def overview(page, issuers):
    for period in ("quarterly", "annual"):
        page.locator(f'[data-period="{period}"]').click()
        for symbol, record in issuers.items():
            page.select_option("#company", symbol)
            card = page.locator("#bonds")
            assert "Company bonds" in card.inner_text()
            assert "Treasury" not in card.inner_text()
            assert page.evaluate("document.body.scrollWidth <= innerWidth"), symbol
            if symbol == "TSLA":
                groups = card.locator(".noteGroup").all_inner_texts()
                assert len(groups) == len(record["groups"])
                for text, group in zip(groups, record["groups"], strict=True):
                    assert group["type"] in text
                    assert f"${group['principalMillions']:,}M" in text
                continue
            rows = record["bonds"]
            shown = card.locator(".bondRow").evaluate_all(
                """items => items.map(row => [
                  row.querySelector("time").dateTime,
                  parseFloat(row.querySelector("strong").textContent),
                  row.querySelector("time").textContent.endsWith("*")
                ])"""
            )
            assert shown == rows[:6], symbol
            assert card.locator("tbody tr").count() == len(rows)
            assert card.locator(".bondRow .bondBar rect:last-child").evaluate_all(
                """bars => bars.every(bar => bar.getBoundingClientRect().width > 0
                           && parseFloat(bar.getAttribute("width")) <= 100)"""
            )
            if symbol in ("LIN", "SLB"):
                assert "Subsidiary issuer" in card.inner_text()
    page.select_option("#company", "NFLX")
    page.click("#showBonds")
    assert page.locator("#bondDetails").is_visible()
    assert page.locator("#bondDetails tbody").inner_text().count("Yes") == 2
    page.keyboard.press("Escape")
    assert page.locator("#bondDetails").is_hidden()


def treasury(page, snapshot):
    page.click('nav [href="#treasury"]')
    panel = page.locator(".tenorPanel")
    rates = snapshot["rates"]
    for days in (1, 21, 63, 252):
        page.click(f'[data-lookback="{days}"]')
        assert panel.locator("svg path, svg circle").count() == 0
        assert panel.locator("svg rect[fill]").count() == 2 * len(snapshot["tenors"])
        labels = panel.locator(".hot").evaluate_all(
            'bars => bars.map(bar => bar.getAttribute("aria-label"))'
        )
        assert len(labels) == len(snapshot["tenors"])
        for i, label in enumerate(labels, 1):
            for row in (rates[-1], rates[-1 - days]):
                assert f"{row[i]:.2f}%" in label
        panel.locator(".hot").first.focus()
        assert panel.locator(".tip.show").inner_text().split() == labels[0].split()
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert panel.locator('text[text-anchor="middle"]').evaluate_all(
            """ticks => ticks.every((tick, i) => i === 0 ||
               tick.getBoundingClientRect().left >= ticks[i-1].getBoundingClientRect().right)"""
        )


def main():
    snapshot = json.loads((DOCS / "snapshot.json").read_text())
    issuers = json.loads((DOCS / "bonds.json").read_text())["issuers"]
    assert {c["symbol"] for c in snapshot["issuers"]} == set(issuers)
    handler = partial(SimpleHTTPRequestHandler, directory=DOCS)
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), handler) as server,
        sync_playwright() as p,
    ):
        url = f"http://127.0.0.1:{server.server_port}/"
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        for width in (1440, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 980})
            errors = []
            page.on("pageerror", lambda exc, log=errors: log.append(str(exc)))
            page.goto(url)
            overview(page, issuers)
            treasury(page, snapshot)
            assert not errors, errors
            page.close()
            print(
                f"{width}px passed for {len(issuers)} companies and four comparison periods"
            )
        page = browser.new_page()
        page.route("**/bonds.json", lambda route: route.abort())
        page.goto(url)
        assert "Bond data unavailable" in page.locator("#bonds").inner_text()
        assert page.locator(".kpis").is_visible()
        page.click('nav [href="#treasury"]')
        page.locator(".tenorPanel").wait_for()
        print("Unavailable bond snapshot fallback passed")
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()
