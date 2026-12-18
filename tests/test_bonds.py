"""Check the published terms and fail closed on invalid SEC inputs."""

import json
from pathlib import Path

import pytest
from defusedxml import ElementTree as ET

from aegis.bonds import AS_OF, BASE, ENTITIES, NS, SOURCES, add_bond, build, fixed_bonds
from aegis.public_sources import ISSUERS


def test_published_bond_terms():
    data = json.loads(
        (Path(__file__).resolve().parents[1] / "docs/bonds.json").read_text()
    )
    assert data["asOf"] == AS_OF
    assert data["sources"] == {
        k: {"url": BASE + path, "sha256": sha} for k, (path, sha) in SOURCES.items()
    }
    issuers = data["issuers"]
    assert set(issuers) == set(ISSUERS) == set(ENTITIES) | {"TSLA"}
    assert sum(len(x.get("bonds", [])) for x in issuers.values()) == 1083
    for symbol, (name, _) in ENTITIES.items():
        assert issuers[symbol]["issuer"] == name
        rows = issuers[symbol]["bonds"]
        assert rows and rows == sorted(rows)
        assert all(
            d > AS_OF and 0 < rate <= 100 and isinstance(flag, bool)
            for d, rate, flag in rows
        )
    assert issuers["NFLX"]["bonds"][0] == ["2028-04-15", 4.875, False]
    assert issuers["NFLX"]["bonds"][-1] == ["2036-08-15", 5.25, False]
    assert issuers["TSLA"]["groups"][0]["principalMillions"] == 2665
    assert issuers["TSLA"]["groups"][1]["rates"] == [5.08, 6.35]


def test_synthetic_bond_filters():
    raw = f"""<invstOrSec xmlns="{NS["n"]}"><assetCat>DBT</assetCat>
    <issuerCat>CORP</issuerCat><payoffProfile>Long</payoffProfile><curCd>USD</curCd>
    <units>PA</units><isRestrictedSec>N</isRestrictedSec><cusip>TEST</cusip>
    <debtSec><couponKind>Fixed</couponKind><isDefault>N</isDefault>
    <maturityDt>2034-06-01</maturityDt><annualizedRt>3.125</annualizedRt></debtSec>
    </invstOrSec>"""
    rows, seen = [], set()
    for old, new in [
        ("USD", "EUR"),
        ("Fixed", "Floating"),
        ("2034", "2024"),
        ("Long", "Short"),
        ("CORP", "UST"),
    ]:
        add_bond(rows, ET.fromstring(raw.replace(old, new)), seen)
    assert not rows
    add_bond(rows, ET.fromstring(raw), seen)
    assert rows == [["2034-06-01", 3.125, False]]
    with pytest.raises(ValueError, match="duplicate"):
        add_bond(rows, ET.fromstring(raw), seen)


def test_no_partial_release(tmp_path):
    import gzip

    sha = SOURCES["fund"][1]
    (tmp_path / (sha + ".gz")).write_bytes(gzip.compress(b"edited"))
    with pytest.raises(ValueError, match="Unreviewed"):
        build(tmp_path)
    with pytest.raises(ValueError, match="Unexpected fund"):
        fixed_bonds(f'<genInfo xmlns="{NS["n"]}"/>'.encode())
