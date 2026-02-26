from __future__ import annotations

from collections import defaultdict

from .models import CorrectionSuggestion, IntakePayload, Severity, ValidationFinding
from .rules import SEVERITY_POINTS


def _severity_rank(severity: Severity) -> int:
    return {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
    }[severity]


def compute_risk_score(findings: list[ValidationFinding]) -> int:
    total = 0
    for finding in findings:
        total += SEVERITY_POINTS[finding.severity.value]
    return min(100, total)


def approval_probability_from_risk(risk_score: int) -> float:
    # Simple linear baseline for phase 1, intentionally conservative near high risk.
    probability = max(0.02, 1 - (risk_score / 115))
    return round(min(0.99, probability), 3)


def build_suggestions(findings: list[ValidationFinding]) -> list[CorrectionSuggestion]:
    ordered = sorted(findings, key=lambda f: (_severity_rank(f.severity), f.code))
    suggestions: list[CorrectionSuggestion] = []
    for idx, finding in enumerate(ordered, start=1):
        suggestions.append(
            CorrectionSuggestion(
                priority=idx,
                action=finding.recommendation,
                rationale=f"{finding.code}: {finding.detail}",
                blocking=finding.severity in {Severity.CRITICAL, Severity.HIGH},
            )
        )
    return suggestions


def collect_rejection_codes(findings: list[ValidationFinding]) -> list[str]:
    seen: set[str] = set()
    for finding in findings:
        for code in finding.likely_rejection_codes:
            seen.add(code)
    return sorted(seen)


def rewrite_campaign_description(payload: IntakePayload) -> str:
    brand = payload.brand
    campaign = payload.campaign
    intent = campaign.campaign_description.strip() or "transactional and informational updates"

    return (
        f"{brand.legal_company_name or 'The brand'} sends {campaign.use_case or '10DLC'} SMS only to users "
        f"who explicitly opt in via {campaign.opt_in_workflow or 'a documented consent workflow'}. "
        f"Messages are limited to {intent}. Recipients can request help anytime and opt out by replying STOP."
    )


def summarize_findings_by_severity(findings: list[ValidationFinding]) -> dict[str, int]:
    counts = defaultdict(int)
    for finding in findings:
        counts[finding.severity.value] += 1
    return dict(counts)
