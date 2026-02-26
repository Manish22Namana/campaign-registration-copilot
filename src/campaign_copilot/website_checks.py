from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .models import BrandProfile, Severity, ValidationFinding
from .rules import SOURCES

SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style).*?>.*?</\\1>")
TAG_RE = re.compile(r"(?s)<[^>]+>")
WS_RE = re.compile(r"\s+")
TOKEN_RE = re.compile(r"[a-z0-9]+")

PRIVACY_KEYWORDS = {"privacy", "policy"}
TERMS_KEYWORDS = {"terms", "conditions"}
SMS_DISCLOSURE_KEYWORDS = {
    "sms",
    "text message",
    "mobile message",
    "message frequency",
    "msg",
    "reply stop",
    "reply help",
    "opt out",
}

IGNORE_BRAND_TOKENS = {
    "llc",
    "inc",
    "corp",
    "company",
    "co",
    "ltd",
    "services",
    "group",
}


@dataclass
class FetchResult:
    requested_url: str
    ok: bool
    status_code: Optional[int]
    final_url: Optional[str]
    content_type: str
    body: str
    error: Optional[str] = None


LinkFetcher = Callable[[str], FetchResult]


def normalize_url(url: str) -> str:
    value = (url or "").strip()
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme:
        return value
    return f"https://{value}"


def has_valid_host(url: str) -> bool:
    parsed = urlparse(normalize_url(url))
    host = (parsed.netloc or "").split(":", 1)[0]
    return bool(host and "." in host)


def domain_key(url: str) -> str:
    parsed = urlparse(normalize_url(url))
    host = (parsed.netloc or "").split(":", 1)[0].lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def domains_look_aligned(a: str, b: str) -> bool:
    if not a or not b:
        return True
    return a == b or a.endswith(f".{b}") or b.endswith(f".{a}")


def fetch_url(url: str, timeout: float = 4.0) -> FetchResult:
    normalized = normalize_url(url)
    req = Request(
        normalized,
        headers={
            "User-Agent": "CampaignCopilot/0.1 (+https://local.campaign-copilot)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )

    try:
        with urlopen(req, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            content_type = response.headers.get("Content-Type", "")
            raw = response.read(300_000)
            body = raw.decode("utf-8", errors="ignore")
            final_url = response.geturl()
            ok = 200 <= int(status) < 400
            return FetchResult(
                requested_url=normalized,
                ok=ok,
                status_code=int(status),
                final_url=final_url,
                content_type=content_type,
                body=body,
                error=None if ok else f"HTTP {status}",
            )
    except HTTPError as exc:
        return FetchResult(
            requested_url=normalized,
            ok=False,
            status_code=int(exc.code),
            final_url=normalized,
            content_type="",
            body="",
            error=f"HTTP {exc.code}",
        )
    except URLError as exc:
        return FetchResult(
            requested_url=normalized,
            ok=False,
            status_code=None,
            final_url=normalized,
            content_type="",
            body="",
            error=str(exc.reason),
        )
    except Exception as exc:
        return FetchResult(
            requested_url=normalized,
            ok=False,
            status_code=None,
            final_url=normalized,
            content_type="",
            body="",
            error=str(exc),
        )


def _text_from_html(html: str) -> str:
    stripped = SCRIPT_STYLE_RE.sub(" ", html or "")
    stripped = TAG_RE.sub(" ", stripped)
    stripped = unescape(stripped)
    return WS_RE.sub(" ", stripped).lower().strip()


def _contains_any(text: str, phrases: set[str]) -> bool:
    lowered = text.lower()
    return any(phrase in lowered for phrase in phrases)


def _brand_tokens(name: str) -> list[str]:
    tokens = [t for t in TOKEN_RE.findall((name or "").lower()) if len(t) >= 4 and t not in IGNORE_BRAND_TOKENS]
    return tokens[:3]


def audit_website_compliance(
    brand: BrandProfile,
    website_fetcher: Optional[LinkFetcher] = None,
) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    fetcher = website_fetcher or fetch_url
    cache: dict[str, FetchResult] = {}

    def get(url: str) -> FetchResult:
        normalized = normalize_url(url)
        if normalized not in cache:
            cache[normalized] = fetcher(normalized)
        return cache[normalized]

    brand_url = (brand.website or "").strip()
    privacy_url = (brand.privacy_policy_url or "").strip()
    terms_url = (brand.terms_url or "").strip()

    brand_domain = domain_key(brand_url) if brand_url else ""

    if brand_url and has_valid_host(brand_url):
        brand_fetch = get(brand_url)
        if not brand_fetch.ok:
            findings.append(
                ValidationFinding(
                    code="WEBSITE_UNREACHABLE",
                    title="Brand website is not reachable",
                    severity=Severity.HIGH,
                    detail=(
                        "Could not reach the brand website URL from validator. "
                        f"Error: {brand_fetch.error or 'unavailable'}"
                    ),
                    recommendation="Provide a publicly reachable website URL and ensure DNS/SSL are configured.",
                    field_name="brand.website",
                    likely_rejection_codes=["DCA2-402"],
                    source=SOURCES["bandwidth_10dlc"],
                )
            )
        else:
            page_text = _text_from_html(brand_fetch.body)
            tokens = _brand_tokens(brand.legal_company_name)
            if tokens and not any(token in page_text for token in tokens):
                findings.append(
                    ValidationFinding(
                        code="WEBSITE_BRAND_MATCH_WEAK",
                        title="Website content weakly matches brand identity",
                        severity=Severity.MEDIUM,
                        detail="Homepage content does not clearly mention the registered brand name.",
                        recommendation="Add clear legal/business name references on public website pages.",
                        field_name="brand.website",
                        likely_rejection_codes=["DCA2-715"],
                        source=SOURCES["bandwidth_rejections"],
                    )
                )

    if privacy_url and has_valid_host(privacy_url):
        if brand_domain and not domains_look_aligned(domain_key(privacy_url), brand_domain):
            findings.append(
                ValidationFinding(
                    code="PRIVACY_DOMAIN_MISMATCH",
                    title="Privacy policy URL domain differs from brand website",
                    severity=Severity.MEDIUM,
                    detail="Privacy policy should typically be hosted on the brand's main domain or subdomain.",
                    recommendation="Use a privacy policy URL on the same brand domain when possible.",
                    field_name="brand.privacy_policy_url",
                    likely_rejection_codes=["DCA2-805"],
                    source=SOURCES["bandwidth_rejections"],
                )
            )

        privacy_fetch = get(privacy_url)
        if not privacy_fetch.ok:
            findings.append(
                ValidationFinding(
                    code="PRIVACY_URL_UNREACHABLE",
                    title="Privacy policy URL is not reachable",
                    severity=Severity.HIGH,
                    detail=(
                        "Could not reach the privacy policy URL from validator. "
                        f"Error: {privacy_fetch.error or 'unavailable'}"
                    ),
                    recommendation="Publish privacy policy on a public URL and ensure it returns HTTP 200.",
                    field_name="brand.privacy_policy_url",
                    likely_rejection_codes=["DCA2-805"],
                    source=SOURCES["bandwidth_rejections"],
                )
            )
        else:
            privacy_text = _text_from_html(privacy_fetch.body)
            if not _contains_any(privacy_text, PRIVACY_KEYWORDS):
                findings.append(
                    ValidationFinding(
                        code="PRIVACY_PAGE_WEAK",
                        title="Privacy policy content appears incomplete",
                        severity=Severity.MEDIUM,
                        detail="Privacy page does not clearly include policy language.",
                        recommendation="Ensure privacy URL contains a full privacy policy page.",
                        field_name="brand.privacy_policy_url",
                        likely_rejection_codes=["DCA2-805"],
                        source=SOURCES["bandwidth_rejections"],
                    )
                )
            if not _contains_any(privacy_text, SMS_DISCLOSURE_KEYWORDS):
                findings.append(
                    ValidationFinding(
                        code="PRIVACY_SMS_DISCLOSURE_WEAK",
                        title="Privacy policy lacks messaging disclosure",
                        severity=Severity.MEDIUM,
                        detail="Privacy page does not clearly mention SMS/text data handling or messaging disclosures.",
                        recommendation=(
                            "Add SMS/text messaging privacy disclosures (data use, consent, opt-out/help cues)."
                        ),
                        field_name="brand.privacy_policy_url",
                        likely_rejection_codes=["DCA2-805"],
                        source=SOURCES["bandwidth_rejections"],
                    )
                )

    if terms_url and has_valid_host(terms_url):
        if brand_domain and not domains_look_aligned(domain_key(terms_url), brand_domain):
            findings.append(
                ValidationFinding(
                    code="TERMS_DOMAIN_MISMATCH",
                    title="Terms URL domain differs from brand website",
                    severity=Severity.MEDIUM,
                    detail="Terms should typically be hosted on the brand's main domain or subdomain.",
                    recommendation="Use a terms URL on the same brand domain when possible.",
                    field_name="brand.terms_url",
                    likely_rejection_codes=["DCA2-805"],
                    source=SOURCES["bandwidth_rejections"],
                )
            )

        terms_fetch = get(terms_url)
        if not terms_fetch.ok:
            findings.append(
                ValidationFinding(
                    code="TERMS_URL_UNREACHABLE",
                    title="Terms URL is not reachable",
                    severity=Severity.HIGH,
                    detail=(
                        "Could not reach the terms URL from validator. "
                        f"Error: {terms_fetch.error or 'unavailable'}"
                    ),
                    recommendation="Publish terms on a public URL and ensure it returns HTTP 200.",
                    field_name="brand.terms_url",
                    likely_rejection_codes=["DCA2-805"],
                    source=SOURCES["bandwidth_rejections"],
                )
            )
        else:
            terms_text = _text_from_html(terms_fetch.body)
            if not _contains_any(terms_text, TERMS_KEYWORDS):
                findings.append(
                    ValidationFinding(
                        code="TERMS_PAGE_WEAK",
                        title="Terms page content appears incomplete",
                        severity=Severity.MEDIUM,
                        detail="Terms URL does not clearly contain terms/conditions content.",
                        recommendation="Ensure terms URL contains full terms and conditions content.",
                        field_name="brand.terms_url",
                        likely_rejection_codes=["DCA2-805"],
                        source=SOURCES["bandwidth_rejections"],
                    )
                )
            if not _contains_any(terms_text, SMS_DISCLOSURE_KEYWORDS):
                findings.append(
                    ValidationFinding(
                        code="TERMS_SMS_DISCLOSURE_WEAK",
                        title="Terms page lacks messaging disclosure",
                        severity=Severity.MEDIUM,
                        detail="Terms page does not include SMS details like HELP/STOP, frequency, or rates messaging.",
                        recommendation=(
                            "Add SMS terms (message frequency, HELP/STOP, and message/data rate disclosure)."
                        ),
                        field_name="brand.terms_url",
                        likely_rejection_codes=["DCA2-805", "DCA2-611"],
                        source=SOURCES["bandwidth_rejections"],
                    )
                )

    return findings
