import unittest

from campaign_copilot.intake_chat import ChatIntakeCollector


class ChatIntakeCollectorTests(unittest.TestCase):
    def _make_input(self, responses):
        iterator = iter(responses)

        def _input(_prompt: str) -> str:
            try:
                return next(iterator)
            except StopIteration as exc:
                raise AssertionError("Test input exhausted early") from exc

        return _input

    def test_collect_payload_marketing_requires_two_samples(self) -> None:
        outputs = []
        collector = ChatIntakeCollector(
            input_fn=self._make_input(
                [
                    "Acme Home Services LLC",
                    "",
                    "12-3456789",
                    "https://acmehome.com",
                    "Home Services",
                    "compliance@acmehome.com",
                    "+14155550101",
                    "100 Main Street",
                    "San Francisco",
                    "CA",
                    "94105",
                    "",
                    "https://acmehome.com/privacy",
                    "https://acmehome.com/terms",
                    "Marketing",
                    "",
                    "Promotional updates for opted-in customers only.",
                    "Users opt in by checking an unchecked SMS consent box.",
                    "Checkout page checkbox",
                    "Reply HELP for support",
                    "Reply STOP to unsubscribe",
                    "y",
                    "n",
                    "n",
                    "n",
                    "Acme: Deal this week. Reply STOP to opt out.",
                    "Acme: Details https://acmehome.com/deals Reply HELP for help, STOP to stop.",
                    "n",
                ]
            ),
            print_fn=outputs.append,
        )

        payload = collector.collect_payload()

        self.assertEqual(payload.brand.country, "US")
        self.assertEqual(payload.campaign.use_case, "Marketing")
        self.assertEqual(len(payload.campaign.sample_messages), 2)
        self.assertTrue(payload.campaign.includes_embedded_links)
        self.assertFalse(payload.campaign.includes_embedded_phone)

    def test_collect_payload_retries_invalid_boolean_answer(self) -> None:
        outputs = []
        collector = ChatIntakeCollector(
            input_fn=self._make_input(
                [
                    "Northwind Logistics LLC",
                    "",
                    "98-7654321",
                    "https://northwind.com",
                    "Logistics",
                    "ops@northwind.com",
                    "+13015550100",
                    "1 Dock Ave",
                    "Seattle",
                    "WA",
                    "98101",
                    "US",
                    "",
                    "",
                    "Customer Care",
                    "",
                    "Operational status updates for existing customers.",
                    "Customers provide consent in account settings SMS toggle.",
                    "Account settings opt-in",
                    "",
                    "",
                    "maybe",
                    "yes",
                    "",
                    "",
                    "",
                    "Northwind: Your delivery window is 2-4 PM. Reply STOP to opt out.",
                    "y",
                    "Northwind: Track at https://northwind.com/track Reply HELP for help.",
                    "n",
                ]
            ),
            print_fn=outputs.append,
        )

        payload = collector.collect_payload()

        self.assertTrue(payload.campaign.includes_embedded_links)
        self.assertEqual(len(payload.campaign.sample_messages), 2)
        self.assertTrue(any("Please answer y or n." in line for line in outputs))


if __name__ == "__main__":
    unittest.main()
