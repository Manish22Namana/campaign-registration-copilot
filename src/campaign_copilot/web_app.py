from __future__ import annotations

import argparse
from html import escape
from typing import Any
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from .models import IntakePayload, Phase1Result
from .workflow import CampaignComplianceWorkflow


def _empty_payload() -> dict[str, Any]:
    return {
        "brand": {
            "legal_company_name": "",
            "display_name": "",
            "ein": "",
            "website": "",
            "vertical": "",
            "contact_email": "",
            "contact_phone": "",
            "street_address": "",
            "city": "",
            "state": "",
            "postal_code": "",
            "country": "US",
            "privacy_policy_url": "",
            "terms_url": "",
        },
        "campaign": {
            "use_case": "",
            "sub_use_case": "",
            "campaign_description": "",
            "call_to_action": "",
            "opt_in_workflow": "",
            "sample_messages": [],
            "help_message": "",
            "opt_out_message": "",
            "includes_embedded_links": False,
            "includes_embedded_phone": False,
            "direct_lending": False,
            "age_gated": False,
        },
    }


def _form_get(form: dict[str, list[str]], key: str, default: str = "") -> str:
    values = form.get(key)
    if not values:
        return default
    return values[0]


def _form_bool(form: dict[str, list[str]], key: str) -> bool:
    value = _form_get(form, key, "").strip().lower()
    return value in {"1", "true", "yes", "on", "y"}


def _messages_from_text(blob: str) -> list[str]:
    lines = [line.strip() for line in blob.splitlines()]
    return [line for line in lines if line]


def payload_from_form(form: dict[str, list[str]]) -> IntakePayload:
    sample_messages = _messages_from_text(_form_get(form, "sample_messages"))

    payload_data = {
        "brand": {
            "legal_company_name": _form_get(form, "brand_legal_company_name"),
            "display_name": _form_get(form, "brand_display_name"),
            "ein": _form_get(form, "brand_ein"),
            "website": _form_get(form, "brand_website"),
            "vertical": _form_get(form, "brand_vertical"),
            "contact_email": _form_get(form, "brand_contact_email"),
            "contact_phone": _form_get(form, "brand_contact_phone"),
            "street_address": _form_get(form, "brand_street_address"),
            "city": _form_get(form, "brand_city"),
            "state": _form_get(form, "brand_state"),
            "postal_code": _form_get(form, "brand_postal_code"),
            "country": _form_get(form, "brand_country", "US") or "US",
            "privacy_policy_url": _form_get(form, "brand_privacy_policy_url") or None,
            "terms_url": _form_get(form, "brand_terms_url") or None,
        },
        "campaign": {
            "use_case": _form_get(form, "campaign_use_case"),
            "sub_use_case": _form_get(form, "campaign_sub_use_case") or None,
            "campaign_description": _form_get(form, "campaign_description"),
            "call_to_action": _form_get(form, "campaign_call_to_action"),
            "opt_in_workflow": _form_get(form, "campaign_opt_in_workflow"),
            "sample_messages": sample_messages,
            "help_message": _form_get(form, "campaign_help_message") or None,
            "opt_out_message": _form_get(form, "campaign_opt_out_message") or None,
            "includes_embedded_links": _form_bool(form, "campaign_includes_embedded_links"),
            "includes_embedded_phone": _form_bool(form, "campaign_includes_embedded_phone"),
            "direct_lending": _form_bool(form, "campaign_direct_lending"),
            "age_gated": _form_bool(form, "campaign_age_gated"),
        },
    }

    return IntakePayload.model_validate(payload_data)


def _checkbox(name: str, checked: bool, label: str) -> str:
    return (
        f'<label class="check"><input type="checkbox" name="{name}" value="on"'
        f" {'checked' if checked else ''}> {escape(label)}</label>"
    )


def _as_text(value: Any) -> str:
    return "" if value is None else str(value)


def _input(name: str, label: str, value: Any = "", required: bool = False) -> str:
    req = " required" if required else ""
    return (
        "<label>"
        f"<span>{escape(label)}</span>"
        f'<input type="text" name="{name}" value="{escape(_as_text(value))}"{req}>'
        "</label>"
    )


def _textarea(name: str, label: str, value: Any = "", rows: int = 4, required: bool = False) -> str:
    req = " required" if required else ""
    return (
        "<label>"
        f"<span>{escape(label)}</span>"
        f'<textarea name="{name}" rows="{rows}"{req}>{escape(_as_text(value))}</textarea>'
        "</label>"
    )


def _summary_html(result: Phase1Result) -> str:
    badges = []
    badges.append(f"<span class='badge'>Risk: {result.compliance.risk_score}/100</span>")
    badges.append(f"<span class='badge'>Approval: {result.compliance.approval_probability}</span>")
    badges.append(
        "<span class='badge {}'>Ready: {}</span>".format(
            "ok" if result.compliance.pre_submission_ready else "warn",
            str(result.compliance.pre_submission_ready),
        )
    )

    codes = ", ".join(result.compliance.likely_rejection_codes) or "None"

    suggestion_rows = "".join(
        (
            "<tr>"
            f"<td>{s.priority}</td>"
            f"<td>{'BLOCKER' if s.blocking else 'Advisory'}</td>"
            f"<td>{escape(s.action)}</td>"
            f"<td>{escape(s.rationale)}</td>"
            "</tr>"
        )
        for s in result.compliance.suggestions
    )

    findings_rows = "".join(
        (
            "<tr>"
            f"<td>{escape(f.severity.value.upper())}</td>"
            f"<td>{escape(f.code)}</td>"
            f"<td>{escape(f.title)}</td>"
            f"<td>{escape(f.detail)}</td>"
            "</tr>"
        )
        for f in result.intake.findings
    )

    return (
        "<section class='result'>"
        "<h2>Compliance Output</h2>"
        f"<div class='badges'>{''.join(badges)}</div>"
        f"<p><strong>Likely rejection codes:</strong> {escape(codes)}</p>"
        "<h3>Suggested campaign description rewrite</h3>"
        f"<p>{escape(result.compliance.rewritten_campaign_description)}</p>"
        "<h3>Correction suggestions</h3>"
        "<table><thead><tr><th>#</th><th>Type</th><th>Action</th><th>Why</th></tr></thead>"
        f"<tbody>{suggestion_rows or '<tr><td colspan=4>No suggestions</td></tr>'}</tbody></table>"
        "<h3>Validation findings</h3>"
        "<table><thead><tr><th>Severity</th><th>Code</th><th>Title</th><th>Detail</th></tr></thead>"
        f"<tbody>{findings_rows or '<tr><td colspan=4>No findings</td></tr>'}</tbody></table>"
        "</section>"
    )


def _page_html(defaults: dict[str, Any], result: Phase1Result | None = None, error: str | None = None) -> str:
    brand = defaults.get("brand", {})
    campaign = defaults.get("campaign", {})
    sample_blob = "\n".join(_as_text(item) for item in campaign.get("sample_messages", []))

    result_html = _summary_html(result) if result else ""
    error_html = f"<div class='error'>{escape(error)}</div>" if error else ""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Campaign Registration Co-Pilot</title>
<style>
:root {{
  --bg1: #0f172a;
  --bg2: #1e293b;
  --card: rgba(255, 255, 255, 0.92);
  --ink: #0b1324;
  --accent: #d97706;
  --ok: #047857;
  --warn: #b91c1c;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: "Avenir Next", "Manrope", "Segoe UI", sans-serif;
  color: var(--ink);
  background:
    radial-gradient(1000px 500px at 5% 0%, #1d4ed8 0%, transparent 60%),
    radial-gradient(900px 700px at 95% 0%, #f59e0b 0%, transparent 60%),
    linear-gradient(165deg, var(--bg1), var(--bg2));
  min-height: 100vh;
}}
main {{ max-width: 1100px; margin: 24px auto; padding: 0 16px 40px; }}
header h1 {{ color: #f8fafc; margin: 0 0 6px; font-size: 2rem; }}
header p {{ color: #cbd5e1; margin: 0 0 18px; }}
.card {{ background: var(--card); border-radius: 18px; padding: 20px; box-shadow: 0 14px 36px rgba(2, 6, 23, 0.35); }}
.grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }}
section.block {{ border: 1px solid #dbe4f1; border-radius: 12px; padding: 14px; background: #ffffffcc; }}
section.block h2 {{ margin: 0 0 12px; font-size: 1.05rem; }}
label {{ display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; font-size: 0.93rem; }}
input[type=text], textarea {{ border: 1px solid #b9c7db; border-radius: 10px; padding: 10px; font-size: 0.95rem; font-family: inherit; background: #f8fbff; }}
textarea {{ resize: vertical; }}
.check {{ display: flex; align-items: center; gap: 8px; margin: 4px 0 8px; }}
.check input {{ width: 18px; height: 18px; }}
.actions {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; }}
button {{ border: none; border-radius: 12px; padding: 12px 18px; font-weight: 700; cursor: pointer; background: var(--accent); color: #1f2937; }}
button.alt {{ background: #e2e8f0; }}
.error {{ margin: 12px 0; background: #fee2e2; border: 1px solid #fca5a5; color: #7f1d1d; padding: 10px 12px; border-radius: 10px; }}
.result {{ margin-top: 18px; border: 1px solid #d7e3f4; border-radius: 12px; padding: 16px; background: #fff; }}
.badges {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }}
.badge {{ display: inline-block; border-radius: 999px; padding: 5px 10px; background: #e5e7eb; font-size: 0.86rem; }}
.badge.ok {{ background: #d1fae5; color: #065f46; }}
.badge.warn {{ background: #fee2e2; color: #7f1d1d; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 0.9rem; }}
th, td {{ border: 1px solid #dbe4f1; padding: 8px; vertical-align: top; text-align: left; }}
@media (max-width: 860px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<main>
  <header>
    <h1>Campaign Registration Co-Pilot</h1>
    <p>Phase 1 interface: intake + compliance intelligence (pre-submission only).</p>
  </header>
  <div class="card">
    {error_html}
    <form method="post" action="/analyze">
      <div class="grid">
        <section class="block">
          <h2>Brand Data</h2>
          {_input('brand_legal_company_name', 'Legal company name', brand.get('legal_company_name', ''), True)}
          {_input('brand_display_name', 'Display name', brand.get('display_name', ''))}
          {_input('brand_ein', 'EIN', brand.get('ein', ''), True)}
          {_input('brand_website', 'Website', brand.get('website', ''), True)}
          {_input('brand_vertical', 'Vertical', brand.get('vertical', ''), True)}
          {_input('brand_contact_email', 'Contact email', brand.get('contact_email', ''), True)}
          {_input('brand_contact_phone', 'Contact phone', brand.get('contact_phone', ''), True)}
          {_input('brand_street_address', 'Street address', brand.get('street_address', ''), True)}
          {_input('brand_city', 'City', brand.get('city', ''), True)}
          {_input('brand_state', 'State', brand.get('state', ''), True)}
          {_input('brand_postal_code', 'Postal code', brand.get('postal_code', ''), True)}
          {_input('brand_country', 'Country', brand.get('country', 'US'), True)}
          {_input('brand_privacy_policy_url', 'Privacy policy URL', brand.get('privacy_policy_url', ''))}
          {_input('brand_terms_url', 'Terms URL', brand.get('terms_url', ''))}
        </section>

        <section class="block">
          <h2>Campaign Data</h2>
          {_input('campaign_use_case', 'Use case', campaign.get('use_case', ''), True)}
          {_input('campaign_sub_use_case', 'Sub use case', campaign.get('sub_use_case', ''))}
          {_textarea('campaign_description', 'Campaign description', campaign.get('campaign_description', ''), 4, True)}
          {_textarea('campaign_call_to_action', 'Call to action / consent flow', campaign.get('call_to_action', ''), 4, True)}
          {_textarea('campaign_opt_in_workflow', 'Opt-in workflow', campaign.get('opt_in_workflow', ''), 3, True)}
          {_textarea('sample_messages', 'Sample messages (one per line)', sample_blob, 6, True)}
          {_textarea('campaign_help_message', 'HELP message', campaign.get('help_message', ''), 2, False)}
          {_textarea('campaign_opt_out_message', 'Opt-out message', campaign.get('opt_out_message', ''), 2, False)}
          {_checkbox('campaign_includes_embedded_links', bool(campaign.get('includes_embedded_links')), 'Includes embedded links')}
          {_checkbox('campaign_includes_embedded_phone', bool(campaign.get('includes_embedded_phone')), 'Includes embedded phone numbers')}
          {_checkbox('campaign_direct_lending', bool(campaign.get('direct_lending')), 'Direct lending content')}
          {_checkbox('campaign_age_gated', bool(campaign.get('age_gated')), 'Age-gated content')}
        </section>
      </div>

      <div class="actions">
        <button type="submit">Analyze Compliance</button>
        <button class="alt" type="button" onclick="window.location.href='/'">Reset</button>
      </div>
    </form>
    {result_html}
  </div>
</main>
</body>
</html>
"""


class CampaignCopilotWebApp:
    def __init__(self, workflow: CampaignComplianceWorkflow) -> None:
        self.workflow = workflow
        self.defaults = _empty_payload()

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")

        if method == "GET" and path == "/":
            body = _page_html(self.defaults).encode("utf-8")
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [body]

        if method == "POST" and path == "/analyze":
            try:
                content_length = int(environ.get("CONTENT_LENGTH", "0") or "0")
                raw = environ["wsgi.input"].read(content_length).decode("utf-8")
                form = parse_qs(raw, keep_blank_values=True)
                payload = payload_from_form(form)
                result = self.workflow.run(payload)
                prefill = payload.model_dump()
                prefill["campaign"]["sample_messages"] = payload.campaign.sample_messages
                body = _page_html(prefill, result=result).encode("utf-8")
                start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
                return [body]
            except Exception as exc:
                body = _page_html(self.defaults, error=f"Failed to process form: {exc}").encode("utf-8")
                start_response("400 Bad Request", [("Content-Type", "text/html; charset=utf-8")])
                return [body]

        start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
        return [b"Not Found"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run local web UI for Campaign Compliance Co-Pilot phase 1")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8787, help="Port to listen on")
    parser.add_argument(
        "--use-crewai",
        action="store_true",
        help="Enable CrewAI layer (requires crewai + configured model provider)",
    )
    parser.add_argument(
        "--skip-website-link-check",
        action="store_true",
        help="Skip live checks that visit website/privacy/terms URLs",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    workflow = CampaignComplianceWorkflow(
        use_crewai=args.use_crewai,
        verbose=False,
        verify_website_links=not args.skip_website_link_check,
    )
    app = CampaignCopilotWebApp(workflow)

    with make_server(args.host, args.port, app) as httpd:
        print(f"Campaign Copilot UI running at http://{args.host}:{args.port}")
        print("Press Ctrl+C to stop.")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
