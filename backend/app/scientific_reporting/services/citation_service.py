from __future__ import annotations

from app.scientific_reporting.schemas.enums import CitationStyle
from app.scientific_reporting.schemas.report import CitationEntry
from app.scientific_reporting.services.report_context_service import (
    CollectedReportContext,
)


class CitationService:
    """Formats, deduplicates, and verifies citations without fabricating metadata."""

    def build_citations(
        self,
        ctx: CollectedReportContext,
        external_citations: list[CitationEntry],
        style: CitationStyle,
    ) -> list[CitationEntry]:
        raw: list[CitationEntry] = list(external_citations)

        for hyp in ctx.hypotheses:
            for pid in hyp.paper_ids:
                raw.append(
                    CitationEntry(
                        citation_key=pid,
                        source_type="paper",
                        source_id=pid,
                        title=f"Referenced paper {pid}",
                        authors=[],
                        year=None,
                        doi=pid if pid.startswith("10.") else None,
                        arxiv_id=pid if "arxiv" in pid.lower() else None,
                        formatted_text="",
                        metadata_complete=False,
                        warnings=["Metadata incomplete (title/authors/year not supplied in hypothesis paper_ids)."],
                    )
                )

        # Deduplicate by (doi or arxiv_id or source_id)
        deduped: list[CitationEntry] = []
        seen: set[str] = set()
        for idx, entry in enumerate(raw, start=1):
            ident = (entry.doi or entry.arxiv_id or entry.source_id).strip().lower()
            if ident in seen:
                continue
            seen.add(ident)
            complete = bool(entry.title and (entry.authors or entry.doi or entry.arxiv_id))
            warnings = list(entry.warnings)
            if not complete and not warnings:
                warnings.append("Incomplete bibliographic metadata; verify source details.")
            formatted = self.format_citation(entry, style=style, index=len(deduped) + 1)
            key = entry.citation_key or f"ref_{idx}"
            deduped.append(
                entry.model_copy(
                    update={
                        "citation_key": key,
                        "formatted_text": formatted,
                        "metadata_complete": complete,
                        "warnings": warnings,
                    }
                )
            )
        return deduped

    @staticmethod
    def format_citation(
        entry: CitationEntry,
        *,
        style: CitationStyle,
        index: int = 1,
    ) -> str:
        authors_str = ", ".join(entry.authors) if entry.authors else "Unknown Author(s)"
        year_str = str(entry.year) if entry.year else "n.d."
        ident_str = (
            f"doi:{entry.doi}"
            if entry.doi
            else (f"arXiv:{entry.arxiv_id}" if entry.arxiv_id else f"ID:{entry.source_id}")
        )

        if style in (CitationStyle.IEEE, CitationStyle.NUMERIC, CitationStyle.VANCOUVER):
            return f"[{index}] {authors_str}, \"{entry.title},\" ({year_str}). {ident_str}"
        if style == CitationStyle.HARVARD:
            return f"{authors_str} ({year_str}) '{entry.title}', {ident_str}."
        # APA7 / AUTHOR_YEAR
        return f"{authors_str} ({year_str}). {entry.title}. {ident_str}."
