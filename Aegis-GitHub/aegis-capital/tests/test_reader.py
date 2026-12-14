from datetime import UTC, datetime

import pytest
from defusedxml.common import DefusedXmlException
from pydantic import ValidationError

from aegis.reader import Article, news_url, parse_feed

NOW = datetime(2026, 1, 18, tzinfo=UTC)


def item(title, slug="abc", day=14):
    return f"""<item><title>{title} - Example</title><link>https://news.google.com/rss/articles/{slug}</link>
    <pubDate>{day} Jan 2026 12:00:00 GMT</pubDate><source>Example</source></item>"""


def test_feed_dates_deduplication_and_link_validation():
    records = [
        item("A"),
        item("A", "b", 15),
        item("duplicate", "b", 14),
        item("future", "c", 19),
        item("old", "d", 1),
        item("&lt;img&gt;", "e"),
        item("untrusted", "f").replace(
            "news.google.com", "news.google.com.example.org"
        ),
    ]
    body = ("<rss><channel>" + "".join(records) + "</channel></rss>").encode()
    entries = parse_feed(body, NOW)
    assert len(entries) == 1 and entries[0].published.day == 15
    assert entries[0].title == "A" and entries[0].publisher == "Example"
    with pytest.raises(ValidationError):
        Article(
            title="T", publisher="publisher", link="javascript:alert(1)", published=NOW
        )
    with pytest.raises(KeyError):
        news_url("UNKNOWN")


def test_refuse_entities_and_oversize():
    with pytest.raises(DefusedXmlException):
        parse_feed(b'<!DOCTYPE rss [<!ENTITY xx "fake">]><rss/>', NOW)
    with pytest.raises(ValueError):
        parse_feed(b" " * 600001, NOW)
