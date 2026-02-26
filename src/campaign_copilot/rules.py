"""Rule constants sourced from Bandwidth and TCR guidance used in phase 1."""

REQUIRED_BRAND_FIELDS = [
    "legal_company_name",
    "ein",
    "website",
    "vertical",
    "contact_email",
    "contact_phone",
    "street_address",
    "city",
    "state",
    "postal_code",
    "country",
]

REQUIRED_CAMPAIGN_FIELDS = [
    "use_case",
    "campaign_description",
    "call_to_action",
    "opt_in_workflow",
    "sample_messages",
]

# TCR campaign object requires more than one sample for these use cases.
TWO_SAMPLE_USE_CASES = {"marketing", "mixed", "sole_proprietor"}

# Customer care with embedded links should include one message with a link and one without.
LINK_SPLIT_USE_CASES = {"customer_care"}

OPT_OUT_KEYWORDS = {"stop", "end", "cancel", "unsubscribe", "quit"}
HELP_KEYWORDS = {"help", "support"}

URL_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "shorturl.at",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "rebrand.ly",
}

# High-risk terms that frequently trigger content reviews.
SHAFT_KEYWORDS = {
    "sex", "adult", "porn", "escort", "cbd", "cannabis", "marijuana", "hemp",
    "gambling", "casino", "sportsbook", "wager", "betting", "alcohol", "vodka",
    "tobacco", "vape", "firearm", "gun", "rifle",
}

LEAD_GEN_RISK_TERMS = {
    "lead", "affiliate", "third-party", "3rd party", "resold", "partner offer", "co-reg",
}

EIN_REGEX = r"^\d{2}-?\d{7}$"

# Severity score contribution used by risk model.
SEVERITY_POINTS = {
    "critical": 30,
    "high": 20,
    "medium": 10,
    "low": 4,
}

SOURCES = {
    "bandwidth_10dlc": "https://www.bandwidth.com/support/en/articles/12823081-how-to-register-or-import-a-10dlc-campaign",
    "bandwidth_rejections": "https://www.bandwidth.com/support/en/articles/15038814-10dlc-registration-common-campaign-rejections",
    "tcr_campaign_object": "https://developer.campaignregistry.com/cadp/the-campaign-object",
    "tcr_quick_start": "https://developer.campaignregistry.com/cadp/quick-start-guide",
}
