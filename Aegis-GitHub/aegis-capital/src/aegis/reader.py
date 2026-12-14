"""Opt-in personal Google News RSS reader. Display only, outside the agent graph."""

import re
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from pydantic import AwareDatetime, Field

from .contracts import Strict
from .daily import _NoRedirect
from .public_sources import ISSUERS

MAX_SIZE = 600_000
LINK = r"^https://news\.google\.com/rss/articles/[A-Za-z0-9_-]+(\?oc=[0-9]+)?$"
# Query names are company identifiers, never document content.
NAMES = {
    "AMD": "AMD",
    "DE": "Deere",
    "DIS": "Disney",
    "F": "Ford Motor",
    "GOOGL": "Alphabet",
    "JPM": "JPMorgan",
    "PEP": "PepsiCo",
    "SHW": "Sherwin-Williams",
    "LMT": "Lockheed Martin",
    "PG": "Procter",
    "CVX": "Chevron",
    "RTX": "RTX",
    "HD": "Home Depot",
    "UNP": "Union Pacific",
}


class Article(Strict):
    title: str = Field(min_length=1, max_length=360)
    publisher: str = Field(min_length=1, max_length=100)
    published: AwareDatetime
    link: str = Field(pattern=LINK, max_length=3000)


def news_url(symbol: str, rss=False) -> str:
    name = NAMES.get(symbol, ISSUERS[symbol][1])
    params = urlencode(
        {"q": f'"{name}" {symbol} stock', "hl": "en-US", "gl": "US", "ceid": "US:en"}
    )
    return (
        "https://news.google.com/rss/search?"
        if rss
        else "https://news.google.com/search?"
    ) + params


def parse_feed(body: bytes, cutoff: datetime) -> list[Article]:
    if len(body) > MAX_SIZE or cutoff.tzinfo is None:
        raise ValueError("Invalid feed size or cutoff")
    root = fromstring(body, forbid_dtd=True)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Unexpected feed")
    items = []
    for node in root.findall("channel/item"):
        try:
            date = parsedate_to_datetime(node.findtext("pubDate") or "")
            if date.tzinfo is None or not cutoff - timedelta(days=14) <= date <= cutoff:
                continue
            source = (node.findtext("source") or "").strip()
            title = (node.findtext("title") or "").removesuffix(" - " + source).strip()
            if re.search(r"[<>\x00-\x1f\u202a-\u202e\u2066-\u2069]", title + source):
                continue
            items.append(
                Article(
                    title=title,
                    publisher=source,
                    published=date.astimezone(UTC),
                    link=node.findtext("link") or "",
                )
            )
        except (TypeError, ValueError, OverflowError):
            continue
    result = []
    seen = set()
    for item in sorted(items, key=lambda x: x.published, reverse=True):
        label = " ".join(item.title.casefold().split())
        url = item.link.partition("?")[0]
        if label not in seen and url not in seen:
            result.append(item)
            seen.update((label, url))
        if len(result) == 4:
            break
    return result


def read_feeds(symbols, cutoff: datetime) -> dict[str, list[Article]]:
    """One bounded request per known firm. Do not resolve or fetch article links."""
    feeds = {}
    opener = build_opener(_NoRedirect())
    for i, symbol in enumerate(symbols):
        if i:
            time.sleep(1)
        request = Request(
            news_url(symbol, rss=True), headers={"User-Agent": "AegisPersonalRSS/1.0"}
        )
        try:
            with opener.open(request, timeout=10) as response:
                feeds[symbol] = parse_feed(response.read(MAX_SIZE + 1), cutoff)
        except HTTPError as exc:
            if exc.code in (401, 403, 429):
                break
        except (OSError, HTTPException, ValueError, ParseError, DefusedXmlException):
            continue
    return feeds
