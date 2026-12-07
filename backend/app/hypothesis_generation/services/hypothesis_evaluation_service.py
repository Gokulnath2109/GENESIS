from app.hypothesis_generation.generators.base import RawHypothesisCandidate

_VAGUE_PHRASES = (
    "things will improve",
    "properties will improve",
    "results will be better",
    "performance will increase",
)


class HypothesisEvaluationService:
    """Evaluates specificity, testability, falsifiability, and logical consistency."""

    def evaluate(self, candidate: RawHypothesisCandidate) -> tuple[bool, list[str]]:
        issues: list[str] = []
        stmt_lower = candidate.statement.strip().lower()

        if len(candidate.statement.strip()) < 25:
            issues.append("Hypothesis statement is too brief to be scientifically specific.")

        if any(phrase in stmt_lower for phrase in _VAGUE_PHRASES) and len(candidate.variables) < 2:
            issues.append("Statement is overly vague without defined independent/dependent variables.")

        if not candidate.variables:
            issues.append("No measurable variables defined for testability.")

        if not candidate.expected_observations:
            issues.append("No observable predictions specified.")

        if not candidate.falsification_criteria:
            issues.append("Missing falsification criteria; hypothesis must be falsifiable.")

        if not candidate.alternative_explanations:
            issues.append("No alternative explanations documented.")

        if not candidate.supporting_evidence:
            issues.append("No traceable supporting evidence linked.")

        # Critical failures that fail scientific quality gate
        critical_missing = (
            not candidate.falsification_criteria
            or not candidate.variables
            or len(candidate.statement.strip()) < 25
        )
        return (not critical_missing), issues
