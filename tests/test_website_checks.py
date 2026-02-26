import unittest

from campaign_copilot.models import IntakePayload
from campaign_copilot.validators import validate_payload
from campaign_copilot.website_checks import FetchResult, normalize_url


def _base_payload() -> IntakePayload:
    return IntakePayload.model_validate(
        {
            "brand": {
                "legal_company_name": "Acme Home Services LLC",
                "display_name": "Acme Home",
                "ein": "12-3456789",
                "website": "https://acmehome.example",
                "vertical": "Home Services",
                "contact_email": "compliance@acmehome.example",
                "contact_phone": "+1-415-555-0101",
                "street_address": "100 Main Street",
                "city": "San Francisco",
                "state": "CA",
                "postal_code": "94105",
                "country": "US",
                "privacy_policy_url": "https://acmehome.example/privacy",
                "terms_url": "https://acmehome.example/terms",
            },
            "campaign": {
                "use_case": "Marketing",
                "campaign_description": "Promotional updates and reminders sent to existing opted-in customers only.",
                "call_to_action": "Users opt in by checking an unchecked SMS consent checkbox in our form.",
                "opt_in_workflow": "Website signup checkbox with explicit consent",
                "sample_messages": [
                    "Acme Home: Deal this week. Reply STOP to opt out.",
                    "Acme Home: View details https://acmehome.example/deals Reply HELP for help, STOP to stop.",
                ],
                "help_message": "Reply HELP for support",
                "opt_out_message": "Reply STOP to unsubscribe",
                "includes_embedded_links": True,
                "includes_embedded_phone": False,
                "direct_lending": False,
                "age_gated": False,
            },
        }
    )


class WebsiteComplianceTests(unittest.TestCase):
    def test_unreachable_terms_url_adds_blocking_finding(self) -> None:
        payload = _base_payload()

        def fetcher(url: str) -> FetchResult:
            normalized = normalize_url(url)
            if normalized.endswith("/terms"):
                return FetchResult(
                    requested_url=normalized,
                    ok=False,
                    status_code=404,
                    final_url=normalized,
                    content_type="text/html",
                    body="",
                    error="HTTP 404",
                )
            if normalized.endswith("/privacy"):
                return FetchResult(
                    requested_url=normalized,
                    ok=True,
                    status_code=200,
                    final_url=normalized,
                    content_type="text/html",
                    body="Privacy Policy for SMS text messaging. Reply STOP or HELP.",
                    error=None,
                )
            return FetchResult(
                requested_url=normalized,
                ok=True,
                status_code=200,
                final_url=normalized,
                content_type="text/html",
                body="Welcome to Acme Home Services official website.",
                error=None,
            )

        _, _, findings = validate_payload(
            payload,
            verify_website_links=True,
            website_fetcher=fetcher,
        )

        codes = {finding.code for finding in findings}
        self.assertIn("TERMS_URL_UNREACHABLE", codes)

    def test_weak_policy_content_adds_disclosure_findings(self) -> None:
        payload = _base_payload()

        def fetcher(url: str) -> FetchResult:
            normalized = normalize_url(url)
            if normalized.endswith("/privacy"):
                return FetchResult(
                    requested_url=normalized,
                    ok=True,
                    status_code=200,
                    final_url=normalized,
                    content_type="text/html",
                    body="Privacy policy for customer data.",
                    error=None,
                )
            if normalized.endswith("/terms"):
                return FetchResult(
                    requested_url=normalized,
                    ok=True,
                    status_code=200,
                    final_url=normalized,
                    content_type="text/html",
                    body="Terms and conditions for website use.",
                    error=None,
                )
            return FetchResult(
                requested_url=normalized,
                ok=True,
                status_code=200,
                final_url=normalized,
                content_type="text/html",
                body="Welcome to Acme Home Services official website.",
                error=None,
            )

        _, _, findings = validate_payload(
            payload,
            verify_website_links=True,
            website_fetcher=fetcher,
        )

        codes = {finding.code for finding in findings}
        self.assertIn("PRIVACY_SMS_DISCLOSURE_WEAK", codes)
        self.assertIn("TERMS_SMS_DISCLOSURE_WEAK", codes)


if __name__ == "__main__":
    unittest.main()
