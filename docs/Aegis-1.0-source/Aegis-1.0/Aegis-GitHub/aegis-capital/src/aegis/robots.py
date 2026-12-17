"""Conservative REP checks for explicitly authorized public documents.

An allow result cannot authorize a source. Redirects, malformed rules, unknown
responses and temporary failures deny access. No crawl of linked articles.
"""

import re
import time
from fnmatch import fnmatchcase
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .network import require_network

MAX_BYTES = 512 * 1024
_cache = {}


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _normalize(value):
    # Compare encoded octets. Decode escaped ASCII unreserved characters only.
    def convert(m):
        char = chr(int(m[1], 16))
        if char.isascii() and (char.isalnum() or char in "-._~"):
            return char
        return "%" + m[1].upper()

    return re.sub(
        r"%([0-9a-fA-F]{2})", convert, quote(value, safe=":/?[]@!$&'()*+,;=%")
    )


@lru_cache(maxsize=32)
def rules(text, product):
    groups = []
    agents = []
    entries = []
    for line in text.lstrip("\ufeff").splitlines():
        key, _, value = line.partition("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if entries:
                groups.append((agents, entries))
                agents, entries = [], []
            if not value:
                raise ValueError("Invalid agent group")
            agents.append(value.lower())
        elif key in {"allow", "disallow"} and value:
            if not agents or not value.startswith("/"):
                raise ValueError("Malformed policy")
            entries.append((_normalize(value), key == "allow"))
    groups.append((agents, entries))
    specific = any(product.lower() in a for a, _ in groups)
    return [
        item
        for a, r in groups
        if (product.lower() if specific else "*") in a
        for item in r
    ]


def allowed(text, product, path):
    target = _normalize(path)
    matches = []
    for pattern, permit in rules(text, product):
        expr = pattern[:-1] if pattern.endswith("$") else pattern + "*"
        # Only '*' and final '$' are operators. Quote shell pattern syntax.
        expr = expr.replace("[", "[[]").replace("?", "[?]")
        if fnmatchcase(target, expr):
            matches.append((len(pattern.encode()), permit))
    return max(matches, default=(0, True))[1]


def check(url, contact, *, official_api=False, fetch=None):
    """One cached policy per origin. Missing policy only permits registered APIs."""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in {
        "www.sec.gov",
        "data.sec.gov",
        "home.treasury.gov",
    }:
        raise PermissionError("Unregistered source")
    now = time.monotonic()
    origin = "https://" + parsed.netloc
    expires, text = _cache.get(origin, (0, None))
    if expires <= now:
        if fetch is None:
            require_network()
            fetch = build_opener(ProxyHandler({}), RejectRedirect()).open
        try:
            with fetch(
                Request(origin + "/robots.txt", headers={"User-Agent": contact}),
                timeout=10,
            ) as reply:
                if (
                    reply.status != 200
                    or reply.headers.get_content_type() != "text/plain"
                ):
                    raise PermissionError("Unverified robots response")
                body = reply.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise PermissionError("Policy too large")
                text = body.decode("utf-8-sig")
        except HTTPError as exc:
            if exc.code not in (404, 410):
                raise PermissionError("Robots retrieval denied") from None
            text = None
        except (OSError, UnicodeError) as exc:
            raise PermissionError("Robots unavailable") from exc
        _cache[origin] = (now + (3600 if text is None else 86400), text)
    target = parsed.path + ("?" + parsed.query if parsed.query else "")
    if (text is None and not official_api) or (
        text is not None and not allowed(text, "Aegis", target)
    ):
        raise PermissionError("Access denied by source policy")
