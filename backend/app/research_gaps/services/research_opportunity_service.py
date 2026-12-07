import hashlib

from app.research_gaps.schemas.gap import ResearchGapCandidate, ResearchOpportunity


class ResearchOpportunityService:
    """Generates structured research opportunities for downstream Module 07 consumption."""

    def generate_for_gap(self, gap: ResearchGapCandidate) -> list[ResearchOpportunity]:
        concepts = gap.scientific_concepts or [gap.domain]
        topic = ", ".join(concepts[:3])
        seed = f"{gap.gap_id}|{topic}"
        opp_id = "opp-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]

        evidence_ids = [
            e.evidence_id or e.claim_id or e.paper_id or e.document_id or "ref"
            for e in gap.supporting_evidence[:5]
        ]

        return [
            ResearchOpportunity(
                opportunity_id=opp_id,
                title=f"Investigate {gap.title}",
                research_question=(
                    f"How can future work address '{gap.title}' in {gap.domain} "
                    f"involving {topic}?"
                ),
                problem_description=gap.description,
                scientific_concepts=concepts,
                related_entities=gap.entity_ids,
                supporting_evidence_ids=evidence_ids,
                potential_direction=(
                    f"Conduct targeted synthesis and comparative evaluation around {topic}."
                ),
                needed_evidence=(
                    "Independent peer-reviewed studies and multi-condition experimental/computational benchmarks."
                ),
                suggested_literature_searches=[
                    f"{topic} {gap.domain}",
                    f"{concepts[0]} benchmark validation",
                ],
                potential_investigation=(
                    "Formulate testable hypotheses (Module 07) and evaluate experimental feasibility (Module 09)."
                ),
                limitations=list(gap.warnings) or [
                    "Opportunity derived from current GENESIS corpus coverage."
                ],
                uncertainties=[
                    "Corpus incompleteness may obscure existing studies outside indexed providers."
                ],
            )
        ]
