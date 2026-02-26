from __future__ import annotations

import argparse
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - optional dependency
    def load_dotenv() -> None:
        return None

from .intake_chat import ChatIntakeCollector
from .models import IntakePayload
from .workflow import CampaignComplianceWorkflow


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Campaign Compliance Co-Pilot phase 1 (intake + compliance intelligence)."
    )
    parser.add_argument("--input", help="Path to input JSON payload")
    parser.add_argument(
        "--chat-intake",
        action="store_true",
        help="Launch interactive chat intake to collect payload in terminal",
    )
    parser.add_argument(
        "--save-intake",
        help="When using --chat-intake, optionally save collected payload JSON to this path",
    )
    parser.add_argument("--output", help="Optional path to save full JSON result")
    parser.add_argument(
        "--force-crewai",
        action="store_true",
        help="Force CrewAI agent reasoning even if API keys are not auto-detected",
    )
    parser.add_argument(
        "--disable-crewai",
        action="store_true",
        help="Disable CrewAI and run deterministic validations only",
    )
    parser.add_argument(
        "--skip-website-link-check",
        action="store_true",
        help="Skip live checks that visit website/privacy/terms URLs",
    )
    parser.add_argument("--verbose", action="store_true", help="Verbose CrewAI logging")
    return parser


def main() -> None:
    load_dotenv()
    args = build_parser().parse_args()

    if not args.chat_intake and not args.input:
        raise SystemExit("Provide --input or use --chat-intake.")

    if args.chat_intake:
        collector = ChatIntakeCollector()
        payload = collector.collect_payload()
        if args.save_intake:
            Path(args.save_intake).write_text(payload.model_dump_json(indent=2))
            print(f"\nSaved intake payload to: {args.save_intake}")
    else:
        input_path = Path(args.input)
        payload = IntakePayload.model_validate_json(input_path.read_text())

    use_crewai = None
    if args.force_crewai:
        use_crewai = True
    if args.disable_crewai:
        use_crewai = False

    workflow = CampaignComplianceWorkflow(
        use_crewai=use_crewai,
        verbose=args.verbose,
        verify_website_links=not args.skip_website_link_check,
    )
    result = workflow.run(payload)

    print(f"Risk score: {result.compliance.risk_score}/100")
    print(f"Approval probability: {result.compliance.approval_probability}")
    print(f"Pre-submission ready: {result.compliance.pre_submission_ready}")
    print(f"Live website checks: {not args.skip_website_link_check}")

    if result.compliance.likely_rejection_codes:
        print("Likely rejection codes:", ", ".join(result.compliance.likely_rejection_codes))

    if result.compliance.suggestions:
        print("\nTop correction suggestions:")
        for suggestion in result.compliance.suggestions[:5]:
            marker = "BLOCKER" if suggestion.blocking else "advisory"
            print(f"  {suggestion.priority}. [{marker}] {suggestion.action}")

    if args.output:
        Path(args.output).write_text(result.model_dump_json(indent=2))
        print(f"\nSaved full report to: {args.output}")

    if result.compliance.llm_agent_summary:
        print("\nCrewAI agent summary:")
        print(result.compliance.llm_agent_summary)


if __name__ == "__main__":
    main()
