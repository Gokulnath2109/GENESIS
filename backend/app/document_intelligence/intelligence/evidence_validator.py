from app.document_intelligence.schemas import DocumentPage, ScientificClaim


def validate_claim_evidence(
    claims: list[ScientificClaim],
    pages: list[DocumentPage],
) -> list[ScientificClaim]:
    """
    Verifies that every claim's supporting_passage actually appears in the
    extracted text of its cited page. Rejects unsupported or fabricated quotes.
    """
    page_map = {p.page_number: p.normalized_text for p in pages}
    validated: list[ScientificClaim] = []

    for claim in claims:
        page_text = page_map.get(claim.page_number, "")
        quote = claim.supporting_passage.strip()
        if not quote or quote not in page_text:
            validated.append(
                claim.model_copy(update={"validation_status": "rejected"})
            )
        else:
            start = page_text.find(quote)
            validated.append(
                claim.model_copy(
                    update={
                        "validation_status": "verified_quote",
                        "character_start": start,
                        "character_end": start + len(quote),
                    }
                )
            )
    return validated
