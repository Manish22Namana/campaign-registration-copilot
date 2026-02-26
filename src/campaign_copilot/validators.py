from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlparse

from .models import IntakePayload, Severity, ValidationFinding
from .rules import (
    EIN_REGEX,
    HELP_KEYWORDS,
    LEAD_GEN_RISK_TERMS,
    LINK_SPLIT_USE_CASES,
    OPT_OUT_KEYWORDS,
    REQUIRED_BRAND_FIELDS,
    REQUIRED_CAMPAIGN_FIELDS,
    SHAFT_KEYWORDS,
    SOURCES,
    TWO_SAMPLE_USE_CASES,
    URL_SHORTENERS,
)
from .website_checks import LinkFetcher, audit_website_compliance, has_valid_host

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
NON_ASCII_RE = re.compile(r"[^\x00-\x7F]")


def _norm(text: str | None) -> str:
    return (text or "").strip()


def normalize_use_case(use_case: str) -> str:
    return _norm(use_case).lower().replace("-", "_").replace(" ", "_")


def normalize_ein(ein: str) -> str | None:
    raw = _norm(ein).replace("-", "")
    if len(raw) != 9 or not raw.isdigit():
        return None
    return f"{raw[:2]}-{raw[2:]}"


def validate_payload(
    payload: IntakePayload,
    verify_website_links: bool = False,
    website_fetcher: Optional[LinkFetcher] = None,
) -> tuple[list[str], str | None, list[ValidationFinding]]:
    findings: list[ValidationFinding] = []
    missing_fields: list[str] = []

    brand = payload.brand
    campaign = payload.campaign

    for field in REQUIRED_BRAND_FIELDS:
        value = getattr(brand, field)
        if (isinstance(value, str) and not _norm(value)) or value is None:
            missing_fields.append(f"brand.{field}")

    for field in REQUIRED_CAMPAIGN_FIELDS:
        value = getattr(campaign, field)
        if field == "sample_messages":
            if not value:
                missing_fields.append("campaign.sample_messages")
        elif (isinstance(value, str) and not _norm(value)) or value is None:
            missing_fields.append(f"campaign.{field}")

    if missing_fields:
        findings.append(
            ValidationFinding(
                code="MISSING_REQUIRED_FIELDS",
                title="Missing required intake fields",
                severity=Severity.HIGH,
                detail="Required registration fields are missing.",
                recommendation="Provide all required brand/campaign fields before review.",
                field_name=", ".join(missing_fields),
                likely_rejection_codes=["DCA2-401"],
                source=SOURCES["tcr_campaign_object"],
            )
        )

    normalized_ein = normalize_ein(brand.ein)
    if not re.match(EIN_REGEX, _norm(brand.ein)):
        findings.append(
            ValidationFinding(
                code="INVALID_EIN_FORMAT",
                title="EIN format appears invalid",
                severity=Severity.HIGH,
                detail="EIN should be nine digits (with optional hyphen after the first two digits).",
                recommendation="Use EIN format like 12-3456789.",
                field_name="brand.ein",
                likely_rejection_codes=["DCA2-401"],
                source=SOURCES["bandwidth_10dlc"],
            )
        )

    website = _norm(brand.website)
    if website:
        parsed = urlparse(website if website.startswith("http") else f"https://{website}")
        if not parsed.netloc or "." not in parsed.netloc:
            findings.append(
                ValidationFinding(
                    code="WEBSITE_INVALID",
                    title="Website URL is not valid",
                    severity=Severity.HIGH,
                    detail="The brand website is malformed or missing a valid domain.",
                    recommendation="Provide a valid public website URL for the brand.",
                    field_name="brand.website",
                    likely_rejection_codes=["DCA2-402"],
                    source=SOURCES["bandwidth_10dlc"],
                )
            )

    for field_name, url in [
        ("brand.privacy_policy_url", _norm(brand.privacy_policy_url)),
        ("brand.terms_url", _norm(brand.terms_url)),
    ]:
        if url and not has_valid_host(url):
            findings.append(
                ValidationFinding(
                    code="POLICY_URL_INVALID",
                    title="Policy URL format is invalid",
                    severity=Severity.HIGH,
                    detail=f"{field_name} is malformed or missing a valid domain.",
                    recommendation="Provide a valid public URL for policy and terms pages.",
                    field_name=field_name,
                    likely_rejection_codes=["DCA2-805"],
                    source=SOURCES["bandwidth_rejections"],
                )
            )

    use_case = normalize_use_case(campaign.use_case)
    sample_messages = campaign.sample_messages
    sample_count = len(sample_messages)

    if use_case in TWO_SAMPLE_USE_CASES and sample_count < 2:
        findings.append(
            ValidationFinding(
                code="INSUFFICIENT_SAMPLE_MESSAGES",
                title="Use case requires at least two sample messages",
                severity=Severity.HIGH,
                detail=f"Use case '{campaign.use_case}' needs at least two samples.",
                recommendation="Add at least two realistic, opt-in aligned sample messages.",
                field_name="campaign.sample_messages",
                likely_rejection_codes=["DCA2-404"],
                source=SOURCES["tcr_campaign_object"],
            )
        )

    has_link = any(URL_RE.search(m or "") for m in sample_messages)
    if use_case in LINK_SPLIT_USE_CASES and campaign.includes_embedded_links and sample_count < 2:
        findings.append(
            ValidationFinding(
                code="CUSTOMER_CARE_LINK_SPLIT_MISSING",
                title="Customer care with links needs linked and non-linked samples",
                severity=Severity.MEDIUM,
                detail="Customer care campaigns with embedded links should show one linked and one non-linked message.",
                recommendation="Provide at least one sample with a link and one without a link.",
                field_name="campaign.sample_messages",
                likely_rejection_codes=["DCA2-608"],
                source=SOURCES["bandwidth_10dlc"],
            )
        )

    text_blob = "\n".join([
        campaign.campaign_description,
        campaign.call_to_action,
        campaign.opt_in_workflow,
        *(sample_messages or []),
    ]).lower()

    shaft_hits = sorted([term for term in SHAFT_KEYWORDS if term in text_blob])
    if shaft_hits:
        findings.append(
            ValidationFinding(
                code="SHAFT_CONTENT_RISK",
                title="Possible SHAFT/prohibited content",
                severity=Severity.CRITICAL,
                detail=f"Detected high-risk terms: {', '.join(shaft_hits[:5])}.",
                recommendation="Remove prohibited content or verify campaign is allowed under carrier policy.",
                field_name="campaign.campaign_description",
                likely_rejection_codes=["DCA2-701", "DCA2-715"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    lead_gen_hits = sorted([term for term in LEAD_GEN_RISK_TERMS if term in text_blob])
    if lead_gen_hits:
        findings.append(
            ValidationFinding(
                code="LEAD_GEN_AMBIGUITY",
                title="Lead generation ambiguity detected",
                severity=Severity.HIGH,
                detail=f"Detected lead-gen style terms: {', '.join(lead_gen_hits[:5])}.",
                recommendation="Clarify that recipients gave direct consent and messages are first-party.",
                field_name="campaign.call_to_action",
                likely_rejection_codes=["DCA2-708", "DCA2-710"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    if campaign.includes_embedded_links and not has_link:
        findings.append(
            ValidationFinding(
                code="LINK_FLAG_MISMATCH",
                title="Campaign marked as having links but samples show none",
                severity=Severity.HIGH,
                detail="Embedded links flag is true but sample messages contain no links.",
                recommendation="Either include links in samples or set includes_embedded_links to false.",
                field_name="campaign.includes_embedded_links",
                likely_rejection_codes=["DCA2-601"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    if not campaign.includes_embedded_links and has_link:
        findings.append(
            ValidationFinding(
                code="UNDECLARED_LINKS",
                title="Samples contain links that were not declared",
                severity=Severity.HIGH,
                detail="Sample messages include URLs while includes_embedded_links is false.",
                recommendation="Set includes_embedded_links to true and ensure URL domain is trusted.",
                field_name="campaign.includes_embedded_links",
                likely_rejection_codes=["DCA2-601"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    found_shortener = False
    for sample in sample_messages:
        for link in URL_RE.findall(sample):
            netloc = urlparse(link).netloc.lower().replace("www.", "")
            if any(netloc == d or netloc.endswith(f".{d}") for d in URL_SHORTENERS):
                found_shortener = True
                break
        if found_shortener:
            break

    if found_shortener:
        findings.append(
            ValidationFinding(
                code="URL_SHORTENER_RISK",
                title="URL shortener detected",
                severity=Severity.HIGH,
                detail="Carriers commonly reject campaigns using public URL shorteners.",
                recommendation="Use a branded full-domain URL instead of a shortener.",
                field_name="campaign.sample_messages",
                likely_rejection_codes=["DCA2-801"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    has_phone = any(PHONE_RE.search(m or "") for m in sample_messages)
    if campaign.includes_embedded_phone and not has_phone:
        findings.append(
            ValidationFinding(
                code="PHONE_FLAG_MISMATCH",
                title="Embedded phone flag set but no phone in samples",
                severity=Severity.MEDIUM,
                detail="includes_embedded_phone is true but no sample contains a phone number.",
                recommendation="Add phone number examples or disable includes_embedded_phone.",
                field_name="campaign.includes_embedded_phone",
                likely_rejection_codes=["DCA2-602"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    if not campaign.includes_embedded_phone and has_phone:
        findings.append(
            ValidationFinding(
                code="UNDECLARED_PHONE",
                title="Phone number present but not declared",
                severity=Severity.MEDIUM,
                detail="Samples include phone numbers while includes_embedded_phone is false.",
                recommendation="Set includes_embedded_phone to true if phone numbers are in actual traffic.",
                field_name="campaign.includes_embedded_phone",
                likely_rejection_codes=["DCA2-602"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    has_opt_out = any(any(k in (m or "").lower() for k in OPT_OUT_KEYWORDS) for m in sample_messages)
    if not has_opt_out and not any(k in _norm(campaign.opt_out_message).lower() for k in OPT_OUT_KEYWORDS):
        findings.append(
            ValidationFinding(
                code="MISSING_OPT_OUT_DISCLOSURE",
                title="Opt-out language missing",
                severity=Severity.HIGH,
                detail="At least one sample should clearly provide STOP/END style opt-out instructions.",
                recommendation="Add opt-out disclosure (e.g., Reply STOP to unsubscribe) in sample messages.",
                field_name="campaign.sample_messages",
                likely_rejection_codes=["DCA2-611"],
                source=SOURCES["bandwidth_10dlc"],
            )
        )

    has_help = any(any(k in (m or "").lower() for k in HELP_KEYWORDS) for m in sample_messages)
    if not has_help and not any(k in _norm(campaign.help_message).lower() for k in HELP_KEYWORDS):
        findings.append(
            ValidationFinding(
                code="MISSING_HELP_DISCLOSURE",
                title="HELP/support disclosure missing",
                severity=Severity.MEDIUM,
                detail="Campaign should provide a HELP support path in samples or automated keyword response.",
                recommendation="Include HELP instructions and support contact details.",
                field_name="campaign.sample_messages",
                likely_rejection_codes=["DCA2-611"],
                source=SOURCES["bandwidth_10dlc"],
            )
        )

    for sample in sample_messages:
        if NON_ASCII_RE.search(sample):
            findings.append(
                ValidationFinding(
                    code="NON_ASCII_SAMPLE",
                    title="Non-ASCII characters in sample",
                    severity=Severity.LOW,
                    detail="Special characters may be interpreted as malformed by campaign reviewers.",
                    recommendation="Use plain, clear sample messages without decorative symbols.",
                    field_name="campaign.sample_messages",
                    likely_rejection_codes=["DCA2-404"],
                    source=SOURCES["bandwidth_10dlc"],
                )
            )
            break

    if len(_norm(campaign.campaign_description).split()) < 12:
        findings.append(
            ValidationFinding(
                code="VAGUE_CAMPAIGN_DESCRIPTION",
                title="Campaign description is too short",
                severity=Severity.MEDIUM,
                detail="Description should clearly state who sends messages, to whom, and why.",
                recommendation="Expand the description with sender identity, recipient relationship, and message purpose.",
                field_name="campaign.campaign_description",
                likely_rejection_codes=["DCA2-715"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    call_to_action = _norm(campaign.call_to_action).lower()
    if not any(term in call_to_action for term in ["opt in", "consent", "sign up", "checkbox", "form", "text"]):
        findings.append(
            ValidationFinding(
                code="WEAK_CALL_TO_ACTION",
                title="Call-to-action lacks explicit consent flow",
                severity=Severity.HIGH,
                detail="CTA should explain exactly how users opt in and what they receive.",
                recommendation="Describe consent capture method, expected cadence, and link to terms/privacy.",
                field_name="campaign.call_to_action",
                likely_rejection_codes=["DCA2-806"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    if brand.privacy_policy_url is None or brand.terms_url is None:
        findings.append(
            ValidationFinding(
                code="MISSING_TERMS_PRIVACY_LINKS",
                title="Privacy policy and terms links missing",
                severity=Severity.HIGH,
                detail="Campaigns are often denied when CTA lacks policy/terms references.",
                recommendation="Provide public privacy policy and terms URLs and reference them in CTA.",
                field_name="brand.privacy_policy_url",
                likely_rejection_codes=["DCA2-805"],
                source=SOURCES["bandwidth_rejections"],
            )
        )

    if verify_website_links:
        findings.extend(audit_website_compliance(brand, website_fetcher=website_fetcher))

    return missing_fields, normalized_ein, findings
