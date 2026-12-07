from datetime import UTC, datetime

from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisRecord,
    HypothesisVersionEntry,
)
from app.hypothesis_generation.schemas.request import RefineHypothesisRequest


class HypothesisRefinementService:
    """
    Refines hypothesis clarity, scope, or falsification criteria while
    preserving version history and existing evidence provenance.
    """

    def refine(
        self,
        existing: HypothesisRecord,
        req: RefineHypothesisRequest,
        *,
        refined_by: str,
    ) -> HypothesisRecord:
        history = list(existing.version_history)
        if not history:
            history.append(
                HypothesisVersionEntry(
                    version=existing.version,
                    statement=existing.statement,
                    rationale="Initial generated hypothesis",
                    changed_fields=[],
                    updated_at=existing.created_at,
                    updated_by="system",
                )
            )

        changed_fields: list[str] = []
        new_statement = existing.statement
        if req.statement and req.statement.strip() != existing.statement:
            new_statement = req.statement.strip()
            changed_fields.append("statement")

        new_scope = existing.system_scope
        if req.clarify_scope and req.clarify_scope.strip():
            new_scope = f"{existing.system_scope}; {req.clarify_scope.strip()}"
            changed_fields.append("system_scope")

        new_falsification = list(existing.falsification_criteria)
        if req.additional_falsification_criterion and req.additional_falsification_criterion.strip():
            new_falsification.append(req.additional_falsification_criterion.strip())
            changed_fields.append("falsification_criteria")

        next_version = existing.version + 1
        history.append(
            HypothesisVersionEntry(
                version=next_version,
                statement=new_statement,
                rationale=req.refinement_reason,
                changed_fields=changed_fields,
                updated_at=datetime.now(UTC),
                updated_by=refined_by,
            )
        )

        return existing.model_copy(
            update={
                "version": next_version,
                "statement": new_statement,
                "system_scope": new_scope,
                "falsification_criteria": new_falsification,
                "version_history": history,
                "updated_at": datetime.now(UTC),
            }
        )
