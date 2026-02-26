from __future__ import annotations

from typing import Callable, Optional

from .models import IntakePayload
from .rules import TWO_SAMPLE_USE_CASES
from .validators import normalize_use_case

InputFn = Callable[[str], str]
PrintFn = Callable[[str], None]


class ChatIntakeCollector:
    """Interactive terminal intake for brand/campaign payload collection."""

    def __init__(self, input_fn: InputFn = input, print_fn: PrintFn = print) -> None:
        self._input = input_fn
        self._print = print_fn

    def collect_payload(self) -> IntakePayload:
        self._print("Campaign Registration Co-Pilot - Chat Intake")
        self._print("Provide answers step-by-step. Press Enter to skip optional fields.")

        brand = {
            "legal_company_name": self._ask_required("Brand legal company name"),
            "display_name": self._ask_optional("Brand display name"),
            "ein": self._ask_required("EIN (example: 12-3456789)"),
            "website": self._ask_required("Brand website URL"),
            "vertical": self._ask_required("Brand vertical/industry"),
            "contact_email": self._ask_required("Compliance contact email"),
            "contact_phone": self._ask_required("Compliance contact phone"),
            "street_address": self._ask_required("Street address"),
            "city": self._ask_required("City"),
            "state": self._ask_required("State (2-letter preferred)"),
            "postal_code": self._ask_required("Postal code"),
            "country": self._ask_with_default("Country", "US"),
            "privacy_policy_url": self._ask_optional("Privacy policy URL"),
            "terms_url": self._ask_optional("Terms and conditions URL"),
        }

        self._print("\nCampaign details")
        use_case = self._ask_required("Campaign use case (e.g., Marketing, Customer Care, Mixed)")

        campaign = {
            "use_case": use_case,
            "sub_use_case": self._ask_optional("Campaign sub-use case"),
            "campaign_description": self._ask_required("Campaign description"),
            "call_to_action": self._ask_required("Call-to-action / consent capture flow"),
            "opt_in_workflow": self._ask_required("Opt-in workflow details"),
            "help_message": self._ask_optional("HELP response message"),
            "opt_out_message": self._ask_optional("Opt-out response message"),
            "includes_embedded_links": self._ask_bool("Messages include links?", default=False),
            "includes_embedded_phone": self._ask_bool("Messages include phone numbers?", default=False),
            "direct_lending": self._ask_bool("Direct lending content?", default=False),
            "age_gated": self._ask_bool("Age-gated content?", default=False),
        }

        min_samples = 2 if normalize_use_case(use_case) in TWO_SAMPLE_USE_CASES else 1
        campaign["sample_messages"] = self._ask_sample_messages(min_required=min_samples)

        payload = IntakePayload.model_validate({"brand": brand, "campaign": campaign})
        return payload

    def _ask_required(self, label: str) -> str:
        while True:
            value = self._input(f"{label}: ").strip()
            if value:
                return value
            self._print("This field is required.")

    def _ask_optional(self, label: str) -> Optional[str]:
        value = self._input(f"{label} (optional): ").strip()
        return value or None

    def _ask_with_default(self, label: str, default: str) -> str:
        value = self._input(f"{label} [{default}]: ").strip()
        return value or default

    def _ask_bool(self, label: str, default: bool = False) -> bool:
        default_hint = "Y/n" if default else "y/N"
        while True:
            value = self._input(f"{label} ({default_hint}): ").strip().lower()
            if not value:
                return default
            if value in {"y", "yes", "true", "1"}:
                return True
            if value in {"n", "no", "false", "0"}:
                return False
            self._print("Please answer y or n.")

    def _ask_sample_messages(self, min_required: int) -> list[str]:
        self._print(f"\nSample messages (minimum required: {min_required})")
        samples: list[str] = []

        for idx in range(1, min_required + 1):
            samples.append(self._ask_required(f"Sample message #{idx}"))

        while True:
            add_more = self._ask_bool("Add another sample message?", default=False)
            if not add_more:
                break
            samples.append(self._ask_required(f"Sample message #{len(samples) + 1}"))

        return samples
