import json
import os
import shutil
import subprocess
import sys
from importlib.resources import files
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

import pytest

from aegis import network
from aegis.paths import PROJECT, SNAPSHOT, private_home
from scripts.check_site import preview, validate


def test_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AEGIS_STATE", raising=False)
    monkeypatch.setenv("AEGIS_HOME", str(tmp_path / "new"))
    assert private_home() == tmp_path / "new"
    assert not private_home().exists()
    assert (PROJECT / "pyproject.toml").is_file()
    assert SNAPSHOT == PROJECT / "docs" / "snapshot.json"
    assert network.OFFLINE
    for name in ("lab.html", "research.html", "source_policy.csv", "ops/ui/library.html"):
        assert files("aegis").joinpath(name).read_bytes()
    for name in ("relative", str(PROJECT / "docs"), str(PROJECT / "data")):
        monkeypatch.setenv("AEGIS_HOME", name)
        with pytest.raises(ValueError):
            private_home()


def test_site_boundary(tmp_path):
    folder = tmp_path / "docs"
    shutil.copytree(PROJECT / "docs", folder)
    assert validate(folder)
    for name in (".env", "ledger.sqlite", "run.json", "private.csv", "api.key",
                 "trace.log", "backup.bundle", "kit.zip", "lib.whl", "report.docx"):
        item = folder / name
        item.touch()
        with pytest.raises(ValueError):
            validate(folder)
        item.unlink()
    (folder / "private").mkdir()
    note = folder / "private" / "draft.json"
    note.touch()
    with pytest.raises(ValueError):
        validate(folder)
    note.unlink()
    (folder / "snapshot.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        validate(folder)


def test_preview():
    with preview(validate(), 0) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            client = build_opener(ProxyHandler({}))
            assert b"app.js" in client.open(url, timeout=5).read()
            assert json.load(client.open(url + "/snapshot.json", timeout=5))["issuers"]
            for route in ("/../.env", "/quote.html", "/docs-internal/"):
                with pytest.raises(HTTPError) as err:
                    client.open(url + route, timeout=5)
                assert err.value.code == 404
        finally:
            server.shutdown()
            worker.join()


def test_launcher(tmp_path):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if shell:
        result = subprocess.check_output(
            [shell, "-NoProfile", "-File", str(PROJECT / "aegis.ps1"), "help"], cwd=tmp_path
        )
        assert b"inventory" in result and b"backup" in result
    if sys.prefix == str(PROJECT / ".venv") or sys.prefix == str(PROJECT / ".offline-env"):
        env = {**os.environ, "AEGIS_HOME": str(tmp_path / "private"), "AEGIS_NETWORK": "authorized"}
        env.pop("AEGIS_STATE", None)
        out = subprocess.check_output(
            [sys.executable, "-I", str(PROJECT / "offline.py"), "inventory"], cwd=tmp_path, env=env
        )
        assert json.loads(out)["issuer_count"] > 0
        assert not (tmp_path / "private").exists()
