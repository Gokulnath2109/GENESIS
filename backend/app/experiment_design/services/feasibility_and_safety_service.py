from __future__ import annotations

from datetime import UTC, datetime

from app.experiment_design.exceptions import (
    InvalidReviewTransitionError,
    SafetyReviewRequiredError,
)
from app.experiment_design.schemas.experiment import (
    FeasibilityAssessment,
    FeasibilityStatus,
    StudyCategory,
)
from app.experiment_design.schemas.factors import ExperimentalCondition
from app.experiment_design.schemas.measurements import MeasurementSpec
from app.experiment_design.schemas.request import ReviewDesignRequest
from app.experiment_design.schemas.safety import (
    RiskCategory,
    SafetyReviewSpec,
    SafetyReviewStatus,
)
from app.experiment_design.schemas.sample_size import SampleSizePlan, SampleSizeStatus


class FeasibilityService:
    """Explainable operational & resource feasibility assessor."""

    def assess(
        self,
        category: StudyCategory,
        conditions: list[ExperimentalCondition],
        measurements: list[MeasurementSpec],
        sample_size_plan: SampleSizePlan | None,
        available_resources: list[str],
        constraints: list[str],
    ) -> FeasibilityAssessment:
        required: list[str] = []
        missing_info: list[str] = []
        warnings: list[str] = []
        reasons: list[str] = []

        if category == StudyCategory.COMPUTATIONAL_EXPERIMENT:
            required.append("Local compute environment and validated numerical solver")
        else:
            required.append("Experimental apparatus / measurement instruments")
            if not available_resources:
                missing_info.append("available_resources (equipment, materials, personnel)")

        if len(conditions) > 32:
            warnings.append(f"High condition count ({len(conditions)}) may require staged execution.")

        missing_meas = [m.outcome_variable for m in measurements if "measurement_method" in m.missing_fields]
        if missing_meas:
            missing_info.append(f"Measurement methods for: {', '.join(missing_meas)}")

        if sample_size_plan and sample_size_plan.status == SampleSizeStatus.INSUFFICIENT_INPUTS:
            missing_info.append("Sample-size planning assumptions (power, alpha, effect_size)")

        if category == StudyCategory.COMPUTATIONAL_EXPERIMENT:
            status = FeasibilityStatus.FEASIBLE
            reasons.append("Computational experiment requires only local solver infrastructure.")
        elif not available_resources or missing_info:
            status = FeasibilityStatus.CONDITIONALLY_FEASIBLE
            reasons.append(
                "Scientifically structured, but operational feasibility depends on unverified "
                "resource/instrument availability."
            )
        else:
            status = FeasibilityStatus.FEASIBLE
            reasons.append("Required resources and experimental structure appear compatible with supplied inputs.")

        return FeasibilityAssessment(
            status=status,
            required_resources=required,
            unavailable_resources=[],
            operational_constraints=constraints,
            estimated_duration=None,
            reasons=reasons,
            missing_information=missing_info,
            warnings=warnings,
        )


class SafetyReviewService:
    """Automated safety/ethics screening and human-governed review transition enforcement."""

    _KEYWORD_RISKS: dict[RiskCategory, tuple[str, ...]] = {
        RiskCategory.HUMAN_SUBJECTS: ("patient", "human", "clinical", "participant", "survey", "cohort"),
        RiskCategory.ANIMAL: ("mouse", "mice", "rat", "animal", "zebrafish", "in vivo"),
        RiskCategory.BIOSAFETY: ("bacteria", "virus", "pathogen", "cell culture", "crispr", "toxin", "biohazard"),
        RiskCategory.CHEMICAL: ("acid", "solvent", "electrolyte", "lithium", "toxic", "flammable", "chemical"),
        RiskCategory.ELECTRICAL: ("voltage", "current", "battery", "high-voltage", "circuit", "electrode"),
        RiskCategory.RADIATION: ("x-ray", "laser", "radiation", "uv", "gamma", "isotope"),
        RiskCategory.ENVIRONMENTAL: ("field", "soil", "river", "ecosystem", "release", "environmental"),
    }

    def screen(
        self,
        category: StudyCategory,
        domain: str,
        text_corpus: str,
    ) -> SafetyReviewSpec:
        if category == StudyCategory.COMPUTATIONAL_EXPERIMENT:
            return SafetyReviewSpec(
                safety_status=SafetyReviewStatus.NOT_APPLICABLE,
                ethical_status=SafetyReviewStatus.NOT_APPLICABLE,
                regulatory_status=SafetyReviewStatus.NOT_APPLICABLE,
                risk_categories=[RiskCategory.COMPUTATIONAL_ONLY],
                identified_hazards=[],
                mitigation_requirements=["Verify data privacy and software reproducibility."],
                required_approvals=[],
                supervision_requirements=[],
                review_rationale="Computational-only design; physical lab hazards not applicable.",
            )

        lowered = f"{domain} {text_corpus}".lower()
        detected: list[RiskCategory] = []
        hazards: list[str] = []
        approvals: list[str] = ["Principal Investigator / Lab Safety Review"]

        for risk_cat, keywords in self._KEYWORD_RISKS.items():
            if any(kw in lowered for kw in keywords):
                detected.append(risk_cat)
                hazards.append(f"Potential {risk_cat.value.lower().replace('_', ' ')} considerations detected.")

        if not detected:
            detected.append(RiskCategory.GENERAL_LAB)
            hazards.append("Standard laboratory/experimental safety screening required.")

        if RiskCategory.HUMAN_SUBJECTS in detected:
            approvals.append("Institutional Review Board (IRB) / Human Ethics Committee")
        if RiskCategory.ANIMAL in detected:
            approvals.append("IACUC / Animal Ethics Committee")
        if RiskCategory.BIOSAFETY in detected:
            approvals.append("Institutional Biosafety Committee (IBC)")
        if RiskCategory.CHEMICAL in detected or RiskCategory.RADIATION in detected:
            approvals.append("Environmental Health & Safety (EHS)")

        ethical_status = (
            SafetyReviewStatus.REVIEW_REQUIRED
            if (RiskCategory.HUMAN_SUBJECTS in detected or RiskCategory.ANIMAL in detected)
            else SafetyReviewStatus.NOT_ASSESSED
        )

        return SafetyReviewSpec(
            safety_status=SafetyReviewStatus.REVIEW_REQUIRED,
            ethical_status=ethical_status,
            regulatory_status=SafetyReviewStatus.REVIEW_REQUIRED,
            risk_categories=detected,
            identified_hazards=hazards,
            mitigation_requirements=[
                "Complete institutional hazard assessment and PPE/containment checklist before execution."
            ],
            required_approvals=approvals,
            supervision_requirements=["Qualified principal investigator oversight required."],
            review_rationale=(
                "Automated screening only; human authorization is mandatory before any physical execution."
            ),
        )

    def apply_review(
        self,
        current: SafetyReviewSpec,
        request: ReviewDesignRequest,
        reviewer_id: str,
    ) -> SafetyReviewSpec:
        allowed_transitions = {
            SafetyReviewStatus.NOT_ASSESSED: {
                SafetyReviewStatus.REVIEW_REQUIRED,
                SafetyReviewStatus.UNDER_REVIEW,
                SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
                SafetyReviewStatus.REJECTED,
            },
            SafetyReviewStatus.REVIEW_REQUIRED: {
                SafetyReviewStatus.UNDER_REVIEW,
                SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
                SafetyReviewStatus.REJECTED,
            },
            SafetyReviewStatus.UNDER_REVIEW: {
                SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
                SafetyReviewStatus.REJECTED,
                SafetyReviewStatus.REVIEW_REQUIRED,
            },
            SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER: {
                SafetyReviewStatus.UNDER_REVIEW,
                SafetyReviewStatus.REJECTED,
            },
            SafetyReviewStatus.REJECTED: {
                SafetyReviewStatus.UNDER_REVIEW,
                SafetyReviewStatus.REVIEW_REQUIRED,
            },
            SafetyReviewStatus.NOT_APPLICABLE: {
                SafetyReviewStatus.NOT_APPLICABLE,
            },
        }

        updated = current.model_copy(deep=True)
        for field_name in ("safety_status", "ethical_status", "regulatory_status"):
            target_status = getattr(request, field_name)
            if target_status is None:
                continue
            cur_status = getattr(current, field_name)
            if target_status != cur_status and target_status not in allowed_transitions.get(cur_status, set()):
                raise InvalidReviewTransitionError(
                    f"Cannot transition {field_name} from {cur_status.value} to {target_status.value}."
                )
            if target_status == SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER and not (
                request.reviewer_credentials and request.reviewer_credentials.strip()
            ):
                raise SafetyReviewRequiredError(
                    "Explicit reviewer_credentials are required to record an authorized safety/ethics approval."
                )
            setattr(updated, field_name, target_status)

        updated.reviewed_by = reviewer_id
        updated.reviewed_at = datetime.now(UTC)
        if request.review_notes:
            updated.review_notes = request.review_notes
        return updated
