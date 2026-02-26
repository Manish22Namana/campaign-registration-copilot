import unittest
from io import BytesIO
from urllib.parse import urlencode

from campaign_copilot.models import IntakePayload
from campaign_copilot.web_app import CampaignCopilotWebApp, _messages_from_text, payload_from_form
from campaign_copilot.workflow import CampaignComplianceWorkflow


class WebAppHelpersTests(unittest.TestCase):
    def test_messages_from_text_ignores_blank_lines(self) -> None:
        blob = "First message\n\n  \nSecond message\n"
        self.assertEqual(_messages_from_text(blob), ["First message", "Second message"])

    def test_payload_from_form_maps_fields(self) -> None:
        form = {
            "brand_legal_company_name": ["Acme LLC"],
            "brand_display_name": ["Acme"],
            "brand_ein": ["12-3456789"],
            "brand_website": ["https://acme.example"],
            "brand_vertical": ["Home Services"],
            "brand_contact_email": ["ops@acme.example"],
            "brand_contact_phone": ["+14155550123"],
            "brand_street_address": ["100 Main St"],
            "brand_city": ["San Francisco"],
            "brand_state": ["CA"],
            "brand_postal_code": ["94105"],
            "brand_country": ["US"],
            "brand_privacy_policy_url": ["https://acme.example/privacy"],
            "brand_terms_url": ["https://acme.example/terms"],
            "campaign_use_case": ["Marketing"],
            "campaign_sub_use_case": ["Promotions"],
            "campaign_description": ["Promotional updates for opted-in customers."],
            "campaign_call_to_action": ["Users opt in from website form."],
            "campaign_opt_in_workflow": ["Checkbox at signup."],
            "sample_messages": ["Hello one\nHello two"],
            "campaign_help_message": ["Reply HELP"],
            "campaign_opt_out_message": ["Reply STOP"],
            "campaign_includes_embedded_links": ["on"],
        }

        payload = payload_from_form(form)

        self.assertIsInstance(payload, IntakePayload)
        self.assertEqual(payload.brand.legal_company_name, "Acme LLC")
        self.assertEqual(payload.campaign.sample_messages, ["Hello one", "Hello two"])
        self.assertTrue(payload.campaign.includes_embedded_links)
        self.assertFalse(payload.campaign.includes_embedded_phone)


class WebAppRouteTests(unittest.TestCase):
    def _start_response(self):
        captured = {}

        def _fn(status, headers):
            captured["status"] = status
            captured["headers"] = headers

        return captured, _fn

    def test_get_root_returns_form_html(self) -> None:
        app = CampaignCopilotWebApp(CampaignComplianceWorkflow(use_crewai=False, verify_website_links=False))
        captured, start_response = self._start_response()
        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/",
            "wsgi.input": BytesIO(b""),
            "CONTENT_LENGTH": "0",
        }

        chunks = app(environ, start_response)
        body = b"".join(chunks).decode("utf-8")

        self.assertEqual(captured["status"], "200 OK")
        self.assertIn("Campaign Registration Co-Pilot", body)
        self.assertIn("Analyze Compliance", body)
        self.assertIn('name="campaign_use_case" value=""', body)
        self.assertNotIn("Acme Home Services LLC", body)

    def test_post_analyze_with_optional_blanks_does_not_crash(self) -> None:
        app = CampaignCopilotWebApp(CampaignComplianceWorkflow(use_crewai=False, verify_website_links=False))
        captured, start_response = self._start_response()

        form_data = urlencode(
            {
                "brand_legal_company_name": "Acme LLC",
                "brand_display_name": "Acme",
                "brand_ein": "12-3456789",
                "brand_website": "https://acme.example",
                "brand_vertical": "Home Services",
                "brand_contact_email": "ops@acme.example",
                "brand_contact_phone": "+14155550123",
                "brand_street_address": "100 Main St",
                "brand_city": "San Francisco",
                "brand_state": "CA",
                "brand_postal_code": "94105",
                "brand_country": "US",
                "brand_privacy_policy_url": "",
                "brand_terms_url": "",
                "campaign_use_case": "Marketing",
                "campaign_sub_use_case": "",
                "campaign_description": "Promotional updates for opted-in users only.",
                "campaign_call_to_action": "Users opt in from website checkbox.",
                "campaign_opt_in_workflow": "Website consent checkbox.",
                "sample_messages": "Message one STOP\nMessage two HELP",
                "campaign_help_message": "",
                "campaign_opt_out_message": "",
            }
        ).encode("utf-8")

        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/analyze",
            "wsgi.input": BytesIO(form_data),
            "CONTENT_LENGTH": str(len(form_data)),
            "CONTENT_TYPE": "application/x-www-form-urlencoded",
        }

        chunks = app(environ, start_response)
        body = b"".join(chunks).decode("utf-8")

        self.assertEqual(captured["status"], "200 OK")
        self.assertIn("Compliance Output", body)
        self.assertNotIn("Failed to process form", body)


if __name__ == "__main__":
    unittest.main()
