"""Repack RECORD-verified, already extracted uv wheels for this target, without fetching."""

import base64
import csv
import hashlib
import importlib.metadata as md
import re
import sys
import tomllib
import zipfile
from pathlib import Path


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def pack(cache, output):
    locked = {
        (p["name"], p["version"])
        for p in tomllib.loads(Path("uv.lock").read_text())["package"]
    }
    lines = []
    output.mkdir(exist_ok=False, parents=True)
    for dist in sorted(md.distributions(), key=lambda d: d.name.lower()):
        name, version = normalized(dist.name), dist.version
        if name == "aegis-capital":
            continue
        if (name, version) not in locked:
            raise ValueError(f"Unpinned dependency {name}")
        (root,) = [
            p
            for p in (cache / "wheels-v8/pypi" / name).glob(version + "-*")
            if p.is_symlink()
        ]
        root = root.resolve()
        if not root.is_relative_to(cache.resolve() / "archive-v0"):
            raise ValueError("Unexpected cache destination")
        (info,) = root.glob("*.dist-info")
        tag = next(
            x[5:]
            for x in (info / "WHEEL").read_text().splitlines()
            if x.startswith("Tag: ") and not x.startswith("Tag: py2-")
        )
        wheel = output / (info.name.removesuffix(".dist-info") + "-" + tag + ".whl")
        with (
            (info / "RECORD").open(encoding="utf-8", newline="") as record,
            zipfile.ZipFile(wheel, "x") as archive,
        ):
            for item, expected, length in sorted(csv.reader(record)):
                path = root / item
                if (
                    not path.resolve().is_relative_to(root)
                    or path.is_symlink()
                    or ".." in Path(item).parts
                    or Path(item).is_absolute()
                ):
                    raise ValueError("Unsafe cache record")
                data = path.read_bytes()
                if path != info / "RECORD":
                    algo, encoded = expected.split("=", 1)
                    if (
                        algo not in {"sha256", "sha384", "sha512"}
                        or int(length) != len(data)
                        or base64.urlsafe_b64encode(hashlib.new(algo, data).digest())
                        .decode()
                        .rstrip("=")
                        != encoded
                    ):
                        raise ValueError(f"Cache integrity failure in {name}")
                entry = zipfile.ZipInfo(item)
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = (
                    0o100755 if path.stat().st_mode & 0o111 else 0o100644
                ) << 16
                archive.writestr(entry, data, compresslevel=4)
        with wheel.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        lines.append(f"{name}=={version} --hash=sha256:{digest}\n")
    (output / "requirements.txt").write_text("".join(lines), encoding="utf-8")
    print(len(lines), "verified local wheels")


if __name__ == "__main__":
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
