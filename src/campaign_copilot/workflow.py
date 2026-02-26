from __future__ import annotations

import json
import os
from typing import Optional

from .models import ComplianceAssessment, IntakeAssessment, IntakePayload, Phase1Result
from .scoring import (
    approval_probability_from_risk,
    build_suggestions,
    collect_rejection_codes,
    compute_risk_score,
    rewrite_campaign_description,
)
from .validators import validate_payload
from .website_checks import LinkFetcher


class CampaignComplianceWorkflow:
    """Phase-1 workflow: intake + compliance intelligence (pre-submission only)."""

    def __init__(
        self,
        use_crewai: Optional[bool] = None,
        verbose: bool = False,
        verify_website_links: bool = True,
        website_fetcher: Optional[LinkFetcher] = None,
    ) -> None:
        if use_crewai is None:
            use_crewai = bool(
                os.getenv("OPENAI_API_KEY")
                or os.getenv("ANTHROPIC_API_KEY")
                or os.getenv("GEMINI_API_KEY")
            )
        self.use_crewai = use_crewai
        self.verbose = verbose
        self.verify_website_links = verify_website_links
        self.website_fetcher = website_fetcher

    def run(self, payload: IntakePayload) -> Phase1Result:
        missing_fields, normalized_ein, findings = validate_payload(
            payload,
            verify_website_links=self.verify_website_links,
            website_fetcher=self.website_fetcher,
        )

        risk_score = compute_risk_score(findings)
        approval_probability = approval_probability_from_risk(risk_score)
        rejection_codes = collect_rejection_codes(findings)
        suggestions = build_suggestions(findings)
        rewritten = rewrite_campaign_description(payload)
        pre_submission_ready = not any(
            finding.severity.value in {"critical", "high"} for finding in findings
        )

        llm_summary = None
        if self.use_crewai:
            llm_summary = self._run_crewai_agents(payload, findings, risk_score, approval_probability)

        intake = IntakeAssessment(
            missing_fields=missing_fields,
            normalized_ein=normalized_ein,
            findings=findings,
        )
        compliance = ComplianceAssessment(
            risk_score=risk_score,
            approval_probability=approval_probability,
            likely_rejection_codes=rejection_codes,
            pre_submission_ready=pre_submission_ready,
            rewritten_campaign_description=rewritten,
            suggestions=suggestions,
            llm_agent_summary=llm_summary,
        )

        return Phase1Result(intake=intake, compliance=compliance)

    def _run_crewai_agents(self, payload: IntakePayload, findings, risk_score: int, approval_probability: float) -> str:
        try:
            from crewai import Agent, Crew, Process, Task
        except Exception as exc:  # pragma: no cover - only hit when dependency is missing
            return f"CrewAI disabled: import failed ({exc})."

        payload_json = payload.model_dump_json(indent=2)
        findings_json = json.dumps([f.model_dump(mode="json") for f in findings], indent=2)

        intake_agent = Agent(
            role="10DLC Intake Agent",
            goal="Find missing or invalid campaign registration inputs and explain why they block approval.",
            backstory=(
                "You are a telecom registration specialist who extracts structured gaps from campaign submissions."
            ),
            allow_delegation=False,
            verbose=self.verbose,
        )

        compliance_agent = Agent(
            role="10DLC Compliance Intelligence Agent",
            goal="Estimate approval likelihood and provide highest-impact corrections before submission.",
            backstory=(
                "You are a carrier-policy analyst specializing in DCA2 rejection patterns and remediation."
            ),
            allow_delegation=False,
            verbose=self.verbose,
        )

        intake_task = Task(
            description=(
                "Review this campaign intake payload and list only actionable intake gaps. "
                "Return concise bullets with field name, issue, and required fix.\n\n"
                f"Payload:\n{payload_json}\n\n"
                "Use deterministic findings as anchor evidence where relevant.\n"
                f"Deterministic findings:\n{findings_json}"
            ),
            expected_output="A concise intake gap report with no filler.",
            agent=intake_agent,
        )

        compliance_task = Task(
            description=(
                "Using intake output and deterministic findings, produce a pre-submission compliance brief with: "
                "(1) top blockers, (2) predicted approval confidence, (3) prioritized corrections.\n\n"
                f"Current deterministic risk score: {risk_score}/100\n"
                f"Current deterministic approval probability: {approval_probability}\n"
                f"Findings:\n{findings_json}"
            ),
            expected_output="A short ranked correction plan ready for a registration analyst.",
            agent=compliance_agent,
        )

        crew = Crew(
            agents=[intake_agent, compliance_agent],
            tasks=[intake_task, compliance_task],
            process=Process.sequential,
            verbose=self.verbose,
        )

        try:
            result = crew.kickoff()
            return str(result)
        except Exception as exc:  # pragma: no cover - runtime env dependent
            return f"CrewAI run failed: {exc}"
