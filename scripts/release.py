"""Build a review candidate from an explicit subset of a clean local commit."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import tomllib
import zipfile
from pathlib import Path

from check_site import ROOT, validate


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def add_wheels(payload, folder):
    packages = tomllib.loads(payload["uv.lock"].decode())["package"]
    hashes = {
        (w["url"].split("/")[-1], w["hash"]): (p["name"], p["version"])
        for p in packages for w in p.get("wheels", [])
    }
    lines = {}
    for path in sorted(folder.iterdir()):
        if path.is_symlink() or not path.is_file() or path.suffix != ".whl":
            raise ValueError("Use a dedicated folder containing only locked wheels")
        data = path.read_bytes()
        sha = "sha256:" + digest(data)
        if (path.name, sha) not in hashes:
            raise ValueError("Unrecognized wheel name or hash")
        name, version = hashes[path.name, sha]
        if name in lines:
            raise ValueError("Duplicate dependency")
        lines[name] = f"{name}=={version} --hash={sha}\n"
        payload["wheelhouse/" + path.name] = data
    project = tomllib.loads(payload["pyproject.toml"].decode())
    direct = project["project"]["dependencies"] + project["dependency-groups"]["dev"]
    if not all(re.split("[><=]", req)[0] in lines for req in direct):
        raise ValueError("Missing direct dependencies")
    payload["wheelhouse/requirements.txt"] = "".join(lines.values()).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wheels", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.parent != ROOT / "release" or output.suffix != ".zip":
        parser.error("Use a new release/NAME.zip under this checkout")
    if git("status", "--porcelain", "--untracked-files=no"):
        parser.error("Review and commit tracked changes first")
    validate()
    approved = (ROOT / "scripts/release-files.txt").read_text().splitlines()
    project_files = {".env.example", ".gitattributes", ".gitignore",
                     ".dockerignore", ".github/workflows/test.yml"}
    if not approved or any(
        (name.startswith(("/", ".")) and name not in project_files)
        or ".." in name or "\\" in name or name.startswith("docs-internal/")
        for name in approved
    ):
        parser.error("Invalid source manifest")
    commit = git("rev-parse", "HEAD").decode().strip()
    raw = git("archive", "--format=zip", commit, "--", *approved)
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        payload = {i.filename: source.read(i) for i in source.infolist() if not i.is_dir()}
    if set(payload) != set(approved):
        parser.error("Unexpected source paths")
    for name, data in validate().items():
        if payload["docs/" + name] != data:
            parser.error("Site content differs from checkout")
    if args.wheels:
        add_wheels(payload, args.wheels)
    version = tomllib.loads(payload["pyproject.toml"].decode())["project"]["version"]
    manifest = {"commit": commit, "version": version,
                "sha256": {k: digest(v) for k, v in sorted(payload.items())}}
    payload["MANIFEST.json"] = json.dumps(manifest, indent=2).encode()
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "x") as kit:
        for name, data in sorted(payload.items()):
            kit.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(output) as kit:
        if set(kit.namelist()) != set(payload) or any(kit.read(k) != v for k, v in payload.items()):
            raise ValueError("Archive verification failed")
    print("Local candidate only. Rehearse before distribution.", digest(output.read_bytes()))


if __name__ == "__main__":
    main()
