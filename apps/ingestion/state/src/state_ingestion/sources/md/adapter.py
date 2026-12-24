"""Maryland adapter: Tier B pattern (scraper + source-hash diffing, per
docs/mvp-tech-spec.md §7's instruction for HTML-only states).

No historical point-in-time retrieval exists for this source (the site
serves current law only, `enactments=false` just toggles whether enactment
notes are shown) -- `fetch()` raises if `as_of` is given.

Since no verified code-to-article mapping exists (see `scraper.py`'s
caveat), callers must supply explicit `(article_code, section_number)`
pairs to fetch -- this adapter does not enumerate "all of Maryland law"
on its own.
"""

from __future__ import annotations

from datetime import date

from state_ingestion.common.adapter_base import ScrapedSourceAdapter
from state_ingestion.common.hashing import source_hash
from state_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion
from state_ingestion.sources.md.scraper import MarylandScraper


class MarylandAdapter(ScrapedSourceAdapter):
    state_abbr = "MD"
    state_name = "Maryland"

    def __init__(self, sections: list[tuple[str, str]]) -> None:
        """`sections`: list of (article_code, section_number) pairs to scrape."""
        self.sections = sections

    def fetch(self, as_of: date | None = None) -> IRDocument:
        if as_of is not None:
            raise NotImplementedError(
                "mgaleg.maryland.gov's StatuteText view has no historical-date "
                "parameter; it serves current law only."
            )

        nodes: list[IRCodeNode] = []
        statute_versions: list[IRStatuteVersion] = []

        with MarylandScraper() as scraper:
            for i, (article_code, section_number) in enumerate(self.sections):
                section = scraper.fetch_section(article_code, section_number)
                identifier = f"/md/{article_code}/{section.section_number or section_number}"
                article_label = section.article_name or article_code
                nodes.append(
                    IRCodeNode(
                        identifier=identifier,
                        parent_identifier=None,
                        node_type="section",
                        citation=f"Md. Code, {article_label} § {section.section_number or section_number}",
                        heading=None,
                        sort_order=i,
                        source_url=(
                            "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"
                            f"?article={article_code}&section={section_number}&enactments=false"
                        ),
                    )
                )
                if section.text:
                    statute_versions.append(
                        IRStatuteVersion(
                            code_node_identifier=identifier,
                            effective_date=date.today(),
                            status="active",
                            raw_text=section.text,
                            raw_format="html_scrape",
                            source_hash=source_hash(section.text),
                        )
                    )

        return IRDocument(
            jurisdiction=IRJurisdiction(name=self.state_name, abbreviation=self.state_abbr),
            nodes=nodes,
            statute_versions=statute_versions,
        )
