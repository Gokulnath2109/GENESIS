from __future__ import annotations

from app.scientific_reporting.schemas.enums import ReportValidationStatus
from app.scientific_reporting.schemas.report import (
    ReportValidationResult,
    ScientificReportRecord,
)

_FORBIDDEN_OVERCLAIMS = (
    "this proves the hypothesis",
    "definitively proves",
    "experiment confirmed",
)


class ReportValidationService:
    """Validates report structure, citation resolution, provenance, and scientific consistency."""

    def validate(self, report: ScientificReportRecord) -> ReportValidationResult:
        checks_passed: list[str] = []
        issues: list[str] = []
        warnings: list[str] = list(report.warnings)

        if not report.sections:
            issues.append("Report contains no sections.")
        else:
            checks_passed.append(f"Report contains {len(report.sections)} structured section(s).")

        sec_ids = [s.section_id for s in report.sections]
        if len(sec_ids) != len(set(sec_ids)):
            issues.append("Duplicate section identifiers detected.")
        else:
            checks_passed.append("All section identifiers are unique.")

        # Citation resolution check
        known_keys = {c.citation_key for c in report.citations}
        broken_refs: list[str] = []
        for sec in report.sections:
            for key in sec.citation_keys:
                if key not in known_keys:
                    broken_refs.append(key)
        if broken_refs:
            issues.append(f"Unresolved citation key(s): {', '.join(sorted(set(broken_refs)))}.")
        else:
            checks_passed.append("All section citation keys resolve to bibliography entries.")

        # Incomplete citation metadata disclosure
        incomplete_cits = [c.citation_key for c in report.citations if not c.metadata_complete]
        if incomplete_cits:
            warnings.append(
                f"Incomplete bibliographic metadata for: {', '.join(incomplete_cits)}."
            )

        # Scientific consistency check
        for fig in report.figures:
            if not fig.is_simulated_data and not fig.source_reference:
                issues.append(f"Figure '{fig.figure_id}' lacks source_reference.")

        for sec in report.sections:
            for blk in sec.blocks:
                text_lower = (blk.text or "").lower()
                for phrase in _FORBIDDEN_OVERCLAIMS:
                    if phrase in text_lower and not report.validation_ids:
                        issues.append(
                            f"Section '{sec.heading}' contains unsupported overclaim phrase '{phrase}'."
                        )

        if report.unavailable_modules:
            warnings.append(
                f"Partial report: unavailable source module(s): {', '.join(report.unavailable_modules)}."
            )

        if broken_refs:
            status = ReportValidationStatus.INVALID_CITATION
        elif issues:
            status = ReportValidationStatus.INCONSISTENT_DATA
        elif not report.sections:
            status = ReportValidationStatus.INCOMPLETE
        elif warnings:
            status = ReportValidationStatus.READY_WITH_WARNINGS
        else:
            status = ReportValidationStatus.READY

        return ReportValidationResult(
            status=status,
            checks_passed=checks_passed,
            issues=issues,
            warnings=warnings,
        )
