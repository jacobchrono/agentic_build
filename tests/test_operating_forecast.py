import json
from hashlib import sha256

import pytest

from aegis.data_cli import run
from aegis.paths import SNAPSHOT


def test_forecast_release_entrypoint(capsys):
    if (
        sha256(SNAPSHOT.read_bytes()).hexdigest()
        != "eb8d85dd53f513633810d8fc2821778d813bd8164b71e34cfe1f70979a619689"
    ):
        pytest.skip("Requires December capture")
    run(["forecast", "MSFT", "--as-of", "2026-12-18T12:00:00Z", "--json"])
    company = json.loads(capsys.readouterr().out)["companies"]["MSFT"]
    assert set(company["cases"]) == {"bear", "base", "bull"}
    assert len(company["cases"]["base"]["usd"]) == 3
