"""Check repository Markdown links without opening remote addresses."""

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

root = Path(__file__).resolve().parents[1]
files = [*root.glob("*.md"), *(root / "documentation").rglob("*.md")]
errors = []
count = 0
for path in files:
    source = path.read_text(encoding="utf-8")
    for url in re.findall(r"\]\(([^)\s]+)\)", source):
        ref = urlsplit(url)
        if ref.scheme in ("http", "https"):
            continue
        count += 1
        target = (path.parent / unquote(ref.path)).resolve() if ref.path else path
        if not target.is_relative_to(root) or not target.is_file():
            errors.append(path.name)
        elif ref.fragment:
            titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf8"), re.MULTILINE)
            if ref.fragment not in [re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles]:
                errors.append(path.name)
if errors:
    raise SystemExit("Broken local links in " + ", ".join(errors))
print(f"{len(files)} documents, {count} local links checked")
