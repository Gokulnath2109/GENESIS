import re

from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)

_EXPLICIT_GAP_RE = re.compile(
    r"\b(limitation|limited\s+by|future\s+work|remain[s]?\s+(?:unexplored|unclear|challenging|unknown)|"
    r"insufficient\s+evidence|lack\s+of|not\s+yet\s+(?:investigated|validated|studied)|"
    r"further\s+(?:research|study|investigation)\s+is\s+(?:needed|required))\b",
    re.IGNORECASE,
)


class ExplicitGapAnalyzer(BaseGapAnalyzer):
    """Detects research gaps explicitly stated by authors in limitations/future-work passages."""

    analyzer_name = "explicit_gap_analyzer"
    supported_categories = [GapCategory.EXPLICIT_RESEARCH_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        candidates: list[RawGapCandidate] = []

        for ext in context.extractions:
            doc_id = str(ext.get("document_id") or "")
            paper_id = ext.get("source_paper_id")
            if not doc_id:
                continue

            # 1. Inspect Module 04 claims (skipping rejected quotes)
            for claim in ext.get("claims") or []:
                if claim.get("validation_status") == "rejected":
                    continue
                text = str(claim.get("claim_text") or "")
                is_lim = claim.get("claim_type") == "limitation"
                if not is_lim and not _EXPLICIT_GAP_RE.search(text):
                    continue

                ev = GapEvidenceItem(
                    source_type="document_claim",
                    paper_id=paper_id,
                    document_id=doc_id,
                    claim_id=claim.get("claim_id"),
                    page_number=claim.get("page_number"),
                    section_name=claim.get("section_name"),
                    text_excerpt=claim.get("supporting_passage") or text,
                    character_start=claim.get("character_start"),
                    character_end=claim.get("character_end"),
                    role=EvidenceRole.SUPPORTING,
                    rationale="Author-stated limitation or open research question in extracted claim.",
                )
                candidates.append(
                    RawGapCandidate(
                        title=f"Author-Stated Limitation: {text[:72].rstrip('.')}...",
                        description=f"Authors explicitly noted: {text}",
                        category=GapCategory.EXPLICIT_RESEARCH_GAP,
                        scientific_concepts=list(context.keywords[:5]),
                        paper_ids=[paper_id] if paper_id else [],
                        document_ids=[doc_id],
                        supporting_evidence=[ev],
                        detection_method=self.analyzer_name,
                        detection_rationale="Detected explicit limitation/future-work statement in verified document claim.",
                        is_explicit=True,
                        specificity_hint=80.0,
                    )
                )

            # 2. Inspect future_work sections if not already captured
            for sec in ext.get("sections") or []:
                if sec.get("normalized_section_type") not in ("future_work", "conclusion"):
                    continue
                content = str(sec.get("content") or "")
                for sent in re.split(r"(?<=[.!?])\s+", content):
                    clean = sent.strip()
                    if len(clean) < 25 or not _EXPLICIT_GAP_RE.search(clean):
                        continue
                    if any(
                        clean in (e.text_excerpt or "")
                        for c in candidates
                        for e in c.supporting_evidence
                    ):
                        continue
                    ev = GapEvidenceItem(
                        source_type="document_section",
                        paper_id=paper_id,
                        document_id=doc_id,
                        page_number=sec.get("page_start"),
                        section_name=sec.get("heading"),
                        text_excerpt=clean,
                        role=EvidenceRole.SUPPORTING,
                        rationale="Explicit future research direction identified in document section.",
                    )
                    candidates.append(
                        RawGapCandidate(
                            title=f"Future Work Gap: {clean[:72].rstrip('.')}...",
                            description=f"Identified in section '{sec.get('heading')}': {clean}",
                            category=GapCategory.EXPLICIT_RESEARCH_GAP,
                            scientific_concepts=list(context.keywords[:5]),
                            paper_ids=[paper_id] if paper_id else [],
                            document_ids=[doc_id],
                            supporting_evidence=[ev],
                            detection_method=self.analyzer_name,
                            detection_rationale="Detected explicit future-work statement in document section.",
                            is_explicit=True,
                            specificity_hint=75.0,
                        )
                    )

        return candidates
