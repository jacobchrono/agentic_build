import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from aegis.lab import FAULTS, Lab, app_for, check, inject
from aegis.lab_data import FLOW, annual, generate
from aegis.providers import check_prices


def test_lab_history():
    f, p, m = generate(42, "2025-03-31")
    for x, y in zip((f, p, m), generate(42, "2025-03-31"), strict=True):
        pd.testing.assert_frame_equal(x, y)
    check_prices(p)
    assert len(f) == 600 and len(annual(f)) == 150
    for x in (f, annual(f)):
        np.testing.assert_allclose(x.assets, x.liabilities + x.equity)
        np.testing.assert_allclose(x.cash, x.opening + x.change)
        np.testing.assert_allclose(
            x.change, x.ocf + x.investing + x.financing, atol=1e-9
        )
        np.testing.assert_allclose(x.fcf, x.ocf - x.capex)
        np.testing.assert_allclose(x.gross - x.expenses, x.ebit)
        np.testing.assert_allclose(
            x.groupby("security").cash.shift().dropna(),
            x.loc[x.groupby("security").cumcount() > 0, "opening"],
        )
    np.testing.assert_allclose(
        annual(f)[FLOW],
        f.groupby(["security", f.period.dt.year])[FLOW].sum(),
        atol=1e-8,
    )
    for i in range(1, len(FAULTS)):
        a, b = f.copy(), p.copy()
        a, b = inject(a, b, "LAB-01", i)
        assert check(
            a[a.security == "LAB-01"], b[b.security == "LAB-01"], m.session.max()
        ).startswith(FAULTS[i])


def test_lab_pipeline(tmp_path):
    lab = Lab(tmp_path)
    lab.run()
    origin = "http://127.0.0.1:8765"
    client = TestClient(app_for(lab, 8765), base_url=origin, headers={"Origin": origin})
    assert client.get("/").status_code == 200
    d = client.get("/data").json()
    assert len(d["bonds"]) == 60 and len(d["universe"]) == 30
    assert (
        d["bonds"][0]["price"]
        > client.get("/data?shock=100").json()["bonds"][0]["price"]
    )
    base = d["models"]["Base"]
    assert base["grid"][2]["2.00%"] == pytest.approx(base["bridge"]["fair"])
    b = base["bridge"]
    assert b["equity"] == pytest.approx(b["fair"] * b["shares"])
    w = base["inputs"]["wacc"] / 100
    g = base["inputs"]["terminal"] / 100
    flows = [row["fcff"] for row in base["forecast"]]
    assert len(flows) == 5
    terminal = flows[-1] * (1 + g) / (w - g)
    pv = sum(flow / (1 + w) ** i for i, flow in enumerate(flows, 1))
    assert b["enterprise"] == pytest.approx(pv + terminal / (1 + w) ** 5)
    assert b["fair"] == pytest.approx((b["enterprise"] - b["net_debt"]) / b["shares"])
    assert client.get("/favicon.ico").is_success
    assert client.get("/data?key=LAB-02").json()["models"] != d["models"]
    url = "/model?key=LAB-01&run=" + d["run"]
    for invalid in ({"shares": 0}, {"terminal": w * 100 + 1}, {"unknown": 1}):
        assert client.post(url, json=invalid).status_code == 400
    assert client.post(url, json={"wacc": 1}).status_code == 400
    assert (
        client.post(url, json={"wacc": 25}).json()["result"]["bridge"]["fair"]
        < b["fair"]
    )
    assert (
        client.post(
            "/run", json={}, headers={"Origin": "https://example.org"}
        ).status_code
        == 403
    )
    assert client.post("/run?fault=4", json={}).is_success
    bad = client.get("/data").json()
    assert "models" not in bad and len(bad["universe"]) == 29
    assert client.post(url, json={}).status_code == 409
    lab.run()
    assert lab.data["snapshot"] == d["snapshot"]
    assert len(list((tmp_path / "bronze").glob("*.gz"))) == 2


def test_lab_bootstrap_uses_offline_temporary_state(tmp_path, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    home = tmp_path / "unused-home"
    for name in ("TMP", "TEMP", "TMPDIR"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setenv("AEGIS_HOME", str(home))
    monkeypatch.setenv("AEGIS_NETWORK", "authorized")
    subprocess.run(
        [sys.executable, "-I", "-B", str(root / "offline.py"), "lab", "--validate"],
        cwd=tmp_path, check=True, timeout=120,
    )
    assert (tmp_path / "aegis-synthetic-lab-v1" / "catalog.duckdb").is_file()
    assert not home.exists()
