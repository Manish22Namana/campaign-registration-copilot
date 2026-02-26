import unittest

from campaign_copilot.models import IntakePayload
from campaign_copilot.workflow import CampaignComplianceWorkflow


class Phase1WorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workflow = CampaignComplianceWorkflow(use_crewai=False, verify_website_links=False)

    def test_valid_payload_is_pre_submission_ready(self) -> None:
        payload = IntakePayload.model_validate(
            {
                "brand": {
                    "legal_company_name": "Acme Home Services LLC",
                    "display_name": "Acme Home",
                    "ein": "12-3456789",
                    "website": "https://www.acmehome.com",
                    "vertical": "Home Services",
                    "contact_email": "compliance@acmehome.com",
                    "contact_phone": "+1-415-555-0101",
                    "street_address": "100 Main Street",
                    "city": "San Francisco",
                    "state": "CA",
                    "postal_code": "94105",
                    "country": "US",
                    "privacy_policy_url": "https://www.acmehome.com/privacy",
                    "terms_url": "https://www.acmehome.com/terms",
                },
                "campaign": {
                    "use_case": "Marketing",
                    "campaign_description": "Promotional offers and reminders for existing opted-in customers.",
                    "call_to_action": "Users opt in through an unchecked website checkbox with consent text and policy links.",
                    "opt_in_workflow": "Checkout page checkbox",
                    "sample_messages": [
                        "Acme Home: Save 15% this week. Reply STOP to opt out.",
                        "Acme Home: Book service at https://www.acmehome.com/deals Reply HELP for help, STOP to stop.",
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

        result = self.workflow.run(payload)
        self.assertEqual(result.intake.normalized_ein, "12-3456789")
        self.assertTrue(result.compliance.pre_submission_ready)
        self.assertLessEqual(result.compliance.risk_score, 20)

    def test_invalid_payload_generates_blocking_suggestions(self) -> None:
        payload = IntakePayload.model_validate(
            {
                "brand": {
                    "legal_company_name": "",
                    "display_name": "LeadNow",
                    "ein": "123",
                    "website": "bad-url",
                    "vertical": "Marketing",
                    "contact_email": "",
                    "contact_phone": "",
                    "street_address": "",
                    "city": "",
                    "state": "",
                    "postal_code": "",
                    "country": "US",
                },
                "campaign": {
                    "use_case": "Marketing",
                    "campaign_description": "affiliate lead offers for cannabis products",
                    "call_to_action": "Join now",
                    "opt_in_workflow": "",
                    "sample_messages": ["Best deals at https://bit.ly/xyz"],
                    "includes_embedded_links": False,
                    "includes_embedded_phone": False,
                    "direct_lending": False,
                    "age_gated": False,
                },
            }
        )

        result = self.workflow.run(payload)
        self.assertFalse(result.compliance.pre_submission_ready)
        self.assertGreaterEqual(result.compliance.risk_score, 60)
        self.assertTrue(any(s.blocking for s in result.compliance.suggestions))
        self.assertIn("DCA2-801", result.compliance.likely_rejection_codes)


if __name__ == "__main__":
    unittest.main()
