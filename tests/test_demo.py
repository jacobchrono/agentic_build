from argparse import Namespace

import pytest
from openpyxl import load_workbook

from aegis.pipeline import run


def test_demo(tmp_path):
    args = Namespace(command="demo", as_of="2025-03-31T23:59:59Z")
    run(tmp_path, args)
    run(tmp_path, args)
    (path,) = tmp_path.rglob("ACI_Market*.xlsx")
    book = load_workbook(path)
    assert len(book.sheetnames) == 18
    assert book["Universe_Screener"]["F5"].value == 1198
    assert len(book["Executive_Dashboard"]._charts[0].series) == 5
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="artifact changed"):
        run(tmp_path, args)


def test_release_block(tmp_path, monkeypatch):
    from aegis import pipeline

    data = pipeline.fixtures()
    data["fact_financial_normalized"].loc[0, "assets"] = 0
    monkeypatch.setattr(pipeline, "fixtures", lambda: data)
    with pytest.raises(ValueError, match="balance sheet"):
        run(tmp_path, Namespace(command="demo", as_of="2025-03-31T23:59:59Z"))
    assert not list(tmp_path.rglob("*.xlsx"))
