"""Maryland Code HTML scraper (Tier B: no bulk export, browsable per-section
HTML with a confirmed, stable query-string URL pattern).

Confirmed via a direct fetch of
`mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article={code}&section={id}&enactments=false`:
the response embeds the statute's HTML inside `<div id="StatuteText">` as a
*second*, non-standard `<html>` tag (the page is otherwise normal HTML
chrome around it) -- `lxml.html` with its forgiving parser handles this.
Observed layout inside that div, in order: a centered bold `<span>` holding
the article name ("Article - Agriculture"), one or more "Next" navigation
buttons (page chrome, filtered out below), the section number as plain text
after an HTML `&sect;` entity (e.g. "§1–101."), then the body as `<br>`
seperated paragraphs using non-breaking-space indentation for subsection
letters rather than real markup.

Caveat: Maryland's own two/three-letter `article` codes (e.g. "gag" in the
confirmed sample, which rendered as the Agriculture article rather than the
"General and Government" name the abbreviation suggests) are not derivable
from any pattern found during the audit -- no canonical code-to-article
list was located. `MARYLAND_ARTICLES` below is therefore deliberately left
for the caller to populate from a verified source (the site's own "Statutes"
browse page lists all articles with their codes in the nav), rather than
guessed at here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx
from lxml import html as lxml_html

BASE_URL = "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"

# Identify the scraper honestly rather than spoofing a browser UA -- no
# robots.txt or terms-of-use page was found for this site during the format
# audit (see apps/ingestion/state/README.md's "Access-policy / ToS risk
# notes"), so there is nothing to "comply with," but a traceable UA is the
# baseline good-citizen practice regardless.
_USER_AGENT = "us-law-explainer-state-ingestion/0.1 (statute-text research bot; contact: see repo README)"

# Populate from mgaleg.maryland.gov/mgawebsite/Laws/Statutes's own article
# list before a real ingestion run; left empty here since no verified
# code-to-article mapping was found during the format audit.
MARYLAND_ARTICLES: dict[str, str] = {}


class MarylandScrapeError(RuntimeError):
    pass


@dataclass
class MarylandSection:
    article_code: str
    article_name: str | None
    section_number: str
    text: str


class MarylandScraper:
    def __init__(self, *, timeout: float = 30.0) -> None:
        self._client = httpx.Client(timeout=timeout, headers={"User-Agent": _USER_AGENT})

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "MarylandScraper":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def fetch_section_html(self, article_code: str, section_number: str) -> str:
        resp = self._client.get(
            BASE_URL,
            params={"article": article_code, "section": section_number, "enactments": "false"},
        )
        resp.raise_for_status()
        return resp.text

    def fetch_section(self, article_code: str, section_number: str) -> MarylandSection:
        return parse_statute_page(self.fetch_section_html(article_code, section_number), article_code)


def parse_statute_page(page_html: str, article_code: str) -> MarylandSection:
    doc = lxml_html.fromstring(page_html)
    containers = doc.cssselect("#StatuteText")
    if not containers:
        raise MarylandScrapeError("no #StatuteText div found on page -- site structure may have changed")
    statute_div = containers[0]

    # The embedded <span style="font-weight: bold"> holding "Article - X".
    article_name = None
    for span in statute_div.cssselect("span"):
        text = (span.text_content() or "").strip()
        if text.startswith("Article"):
            article_name = text.replace("Article", "", 1).lstrip(" -\u2013").strip()
            break

    full_text = statute_div.text_content()
    # &nbsp; (U+00A0) is used throughout for subsection-letter indentation
    # rather than real markup; collapse it to a normal space before anything
    # else, so later regexes (and the final stored text) don't carry it.
    full_text = full_text.replace("\u00a0", " ")
    # Strip page-chrome lines the embedded fragment carries (nav buttons,
    # validation widget, bill-search box) that are not part of the statute.
    full_text = re.sub(r"\bNext\b", "", full_text)
    full_text = re.sub(r"Validation.*$", "", full_text, flags=re.DOTALL)

    # Section number appears as "§1–101." (en-dash) right after the article
    # name; capture it and split the remainder off as the body.
    match = re.search(r"\u00a7\s*([0-9A-Za-z.\u2013-]+)\.", full_text)
    section_number = match.group(1).replace("\u2013", "-") if match else ""
    body = full_text[match.end():].strip() if match else full_text.strip()
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n\s*\n+", "\n\n", body).strip()

    return MarylandSection(
        article_code=article_code,
        article_name=article_name,
        section_number=section_number,
        text=body,
    )
