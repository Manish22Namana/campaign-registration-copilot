from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Optional


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


def _as_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return default


def _as_list_str(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    return [str(value)]


@dataclass
class BrandProfile:
    legal_company_name: str = ""
    display_name: str = ""
    ein: str = ""
    website: str = ""
    vertical: str = ""
    contact_email: str = ""
    contact_phone: str = ""
    street_address: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""
    country: str = "US"
    privacy_policy_url: Optional[str] = None
    terms_url: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandProfile":
        return cls(
            legal_company_name=_as_str(data.get("legal_company_name")),
            display_name=_as_str(data.get("display_name")),
            ein=_as_str(data.get("ein")),
            website=_as_str(data.get("website")),
            vertical=_as_str(data.get("vertical")),
            contact_email=_as_str(data.get("contact_email")),
            contact_phone=_as_str(data.get("contact_phone")),
            street_address=_as_str(data.get("street_address")),
            city=_as_str(data.get("city")),
            state=_as_str(data.get("state")),
            postal_code=_as_str(data.get("postal_code")),
            country=_as_str(data.get("country"), "US"),
            privacy_policy_url=data.get("privacy_policy_url"),
            terms_url=data.get("terms_url"),
        )

    def model_dump(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CampaignProfile:
    use_case: str = ""
    sub_use_case: Optional[str] = None
    campaign_description: str = ""
    call_to_action: str = ""
    opt_in_workflow: str = ""
    sample_messages: list[str] = field(default_factory=list)
    help_message: Optional[str] = None
    opt_out_message: Optional[str] = None

    includes_embedded_links: bool = False
    includes_embedded_phone: bool = False
    direct_lending: bool = False
    age_gated: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CampaignProfile":
        return cls(
            use_case=_as_str(data.get("use_case")),
            sub_use_case=data.get("sub_use_case"),
            campaign_description=_as_str(data.get("campaign_description")),
            call_to_action=_as_str(data.get("call_to_action")),
            opt_in_workflow=_as_str(data.get("opt_in_workflow")),
            sample_messages=_as_list_str(data.get("sample_messages")),
            help_message=data.get("help_message"),
            opt_out_message=data.get("opt_out_message"),
            includes_embedded_links=_as_bool(data.get("includes_embedded_links"), False),
            includes_embedded_phone=_as_bool(data.get("includes_embedded_phone"), False),
            direct_lending=_as_bool(data.get("direct_lending"), False),
            age_gated=_as_bool(data.get("age_gated"), False),
        )

    def model_dump(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IntakePayload:
    brand: BrandProfile
    campaign: CampaignProfile

    @classmethod
    def model_validate(cls, data: dict[str, Any]) -> "IntakePayload":
        if not isinstance(data, dict):
            raise ValueError("Payload must be a dictionary")
        brand_data = data.get("brand")
        campaign_data = data.get("campaign")
        if not isinstance(brand_data, dict) or not isinstance(campaign_data, dict):
            raise ValueError("Payload must contain 'brand' and 'campaign' objects")
        return cls(brand=BrandProfile.from_dict(brand_data), campaign=CampaignProfile.from_dict(campaign_data))

    @classmethod
    def model_validate_json(cls, text: str) -> "IntakePayload":
        return cls.model_validate(json.loads(text))

    def model_dump(self) -> dict[str, Any]:
        return {"brand": self.brand.model_dump(), "campaign": self.campaign.model_dump()}

    def model_dump_json(self, indent: int | None = None) -> str:
        return json.dumps(self.model_dump(), indent=indent)


@dataclass
class ValidationFinding:
    code: str
    title: str
    severity: Severity
    detail: str
    recommendation: str
    field_name: Optional[str] = None
    likely_rejection_codes: list[str] = field(default_factory=list)
    source: Optional[str] = None

    def model_dump(self, mode: str | None = None) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        data["field"] = data.pop("field_name")
        return data


@dataclass
class CorrectionSuggestion:
    priority: int
    action: str
    rationale: str
    blocking: bool = False

    def model_dump(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IntakeAssessment:
    missing_fields: list[str] = field(default_factory=list)
    normalized_ein: Optional[str] = None
    findings: list[ValidationFinding] = field(default_factory=list)

    def model_dump(self) -> dict[str, Any]:
        return {
            "missing_fields": self.missing_fields,
            "normalized_ein": self.normalized_ein,
            "findings": [f.model_dump() for f in self.findings],
        }


@dataclass
class ComplianceAssessment:
    risk_score: int
    approval_probability: float
    pre_submission_ready: bool
    rewritten_campaign_description: str
    likely_rejection_codes: list[str] = field(default_factory=list)
    suggestions: list[CorrectionSuggestion] = field(default_factory=list)
    llm_agent_summary: Optional[str] = None

    def model_dump(self) -> dict[str, Any]:
        return {
            "risk_score": self.risk_score,
            "approval_probability": self.approval_probability,
            "likely_rejection_codes": self.likely_rejection_codes,
            "pre_submission_ready": self.pre_submission_ready,
            "rewritten_campaign_description": self.rewritten_campaign_description,
            "suggestions": [s.model_dump() for s in self.suggestions],
            "llm_agent_summary": self.llm_agent_summary,
        }


@dataclass
class Phase1Result:
    intake: IntakeAssessment
    compliance: ComplianceAssessment

    def model_dump(self) -> dict[str, Any]:
        return {
            "intake": self.intake.model_dump(),
            "compliance": self.compliance.model_dump(),
        }

    def model_dump_json(self, indent: int | None = None) -> str:
        return json.dumps(self.model_dump(), indent=indent)
