"""Offline bootstrap for the private, relocatable Aegis source distribution."""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT
PYTHON = (
    ROOT / ".offline-env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
)
WHEELS = ROOT / "wheelhouse"


def install():
    if not (WHEELS / "requirements.txt").is_file():
        raise SystemExit("Matching wheelhouse missing. See documentation/getting-started/OFFLINE_SETUP.md.")
    requirements = (WHEELS / "requirements.txt").read_text(encoding="utf-8").splitlines()
    if not requirements or not all(
        re.fullmatch(r"[a-zA-Z0-9_.-]+==[a-zA-Z0-9.+!-]+ --hash=sha256:[0-9a-f]{64}", line)
        for line in requirements
    ):
        raise SystemExit("Expected pinned local wheels with SHA-256 hashes")
    if PYTHON.parent.parent.exists():
        raise SystemExit(
            "Install into a fresh extraction. Existing environment left intact."
        )
    subprocess.run(
        [sys.executable, "-I", "-m", "venv", "--copies", str(PYTHON.parent.parent)],
        check=True,
    )
    pip = [
        str(PYTHON),
        "-I",
        "-m",
        "pip",
        "--isolated",
        "--disable-pip-version-check",
        "--no-cache-dir",
    ]
    subprocess.run(
        [
            *pip,
            "install",
            "--no-index",
            "--no-deps",
            "--only-binary=:all:",
            "--require-hashes",
            "--no-compile",
            "--find-links",
            str(WHEELS),
            "-r",
            str(WHEELS / "requirements.txt"),
        ],
        check=True,
    )
    subprocess.run([*pip, "check"], check=True)
    print("Installed from local wheels. Run offline.py doctor.")


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("CPython 3.12 with venv is required. No automatic downloads.")
    os.umask(0o077)
    for key in list(os.environ):
        if key in {
            "OPENAI_API_KEY",
            "FINNHUB_API_KEY",
            "ALPHAVANTAGE_API_KEY",
            "AEGIS_ALLOW_SPEND",
            "AEGIS_CONTAINER",
            "OPENAI_BASE_URL",
            "AEGIS_ROLE_PROVIDERS",
            "AEGIS_PROVIDER",
        } or key.startswith("PIP_"):
            os.environ.pop(key, None)
    os.environ.update(
        AEGIS_NETWORK="offline",
        UV_OFFLINE="1",
        UV_PYTHON_DOWNLOADS="never",
        PIP_NO_INDEX="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        OPENAI_AGENTS_DISABLE_TRACING="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PIP_CONFIG_FILE=os.devnull,
    )
    if sys.argv[1:] == ["install"]:
        install()
        return
    if Path(sys.prefix) not in (PYTHON.parent.parent, ROOT / ".venv"):
        if not PYTHON.is_file():
            raise SystemExit("Run offline.py install from the distribution first.")
        args = [str(PYTHON), "-I", "-B", str(ROOT / "offline.py"), *sys.argv[1:]]
        if os.name == "nt":
            raise SystemExit(subprocess.call(args))
        os.execv(PYTHON, args)
    sys.path.insert(0, str(PROJECT / "src"))
    try:
        if sys.argv[1:2] == ["lab"]:
            from aegis.lab import main as lab_main

            return lab_main(sys.argv[2:])
        from aegis.offline import main as run

        run()
    except ModuleNotFoundError as exc:
        raise SystemExit(f"Missing {exc.name}. Check the locked environment.") from None


if __name__ == "__main__":
    main()
