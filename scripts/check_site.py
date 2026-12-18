"""Validate the exact reviewed bytes, optionally serve them from memory on loopback."""

import argparse
import hashlib
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TYPES = {
    ".nojekyll": "text/plain",
    "index.html": "text/html",
    "quote.html": "text/html",
    "app.js": "text/javascript",
    "quote.js": "text/javascript",
    "style.css": "text/css",
    "mark.svg": "image/svg+xml",
    "snapshot.json": "application/json",
    "bonds.json": "application/json",
}


def published_files(folder):
    # Empty directories have no representation in Git. Never follow links.
    for entry in folder.iterdir():
        if entry.is_symlink() or entry.is_junction():
            raise ValueError("Linked site entry")
        if entry.is_dir():
            yield from published_files(entry)
        else:
            yield entry


def validate(folder=ROOT / "docs"):
    hashes = json.loads((ROOT / "scripts/site-sha256.json").read_bytes())
    if (folder.is_symlink() or folder.is_junction() or set(hashes) != set(TYPES)
            or {p.relative_to(folder).as_posix() for p in published_files(folder)} != set(TYPES)):
        raise ValueError("Website file list differs from the reviewed allowlist")
    assets = {}
    for name in TYPES:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError("Linked or invalid asset")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != hashes[name]:
            raise ValueError(f"Unreviewed changes to {name}")
        if name.endswith(".json"):
            if not json.loads(data)["issuers"]:
                raise ValueError("Empty snapshot")
        assets[name] = data
    for name in ("index.html", "quote.html"):
        for url in re.findall(r'(?:href|src)="([^"]+)"', assets[name].decode()):
            ref = urlsplit(url)
            if not ref.scheme and ref.path and ref.path not in TYPES:
                raise ValueError("Broken local HTML reference")
    for ref in (b"snapshot.json", b"bonds.json", b"quote.html"):
        if ref not in assets["app.js"]:
            raise ValueError("Missing dashboard reference")
    return assets


def preview(assets, port=8000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            name = self.path.partition("?")[0].removeprefix("/") or "index.html"
            if name not in assets or name in ("quote.html", "quote.js"):
                self.send_error(404)
                return
            data = assets[name]
            if name == "app.js":
                data = data.replace(b"if (el) el.onclick = () => toggleWidget(kind);",
                                    b"if (el) el.disabled = true;")
            self.send_response(200)
            self.send_header("Content-Type", TYPES[name] + "; charset=utf-8")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-src 'none'")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    try:
        assets = validate()
        print("Nine approved website files verified.")
        if parser.parse_args().serve:
            with preview(assets) as server:
                print("Open http://127.0.0.1:8000/ locally. Ctrl+C to stop.", flush=True)
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        raise SystemExit("Site check failed. Check reviewed assets and port availability.") from error
