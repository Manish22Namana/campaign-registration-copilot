# Campaign Registration Co-Pilot (Phase 1)

An agentic 10DLC campaign compliance assistant built with a CrewAI-style workflow.

This project implements phase 1 of your Campaign Compliance AI Agent:
- Intake Agent
- Compliance Intelligence Agent

It validates brand/campaign registration inputs, checks website/policy links, predicts approval risk, and returns correction suggestions before submission.

## App Description

`Campaign Registration Co-Pilot` helps compliance and telecom teams reduce 10DLC registration rejections by catching issues early.

Core capabilities in this phase:
- Collect and validate required brand + campaign fields
- Detect common carrier/TCR rejection patterns (DCA2-style issues)
- Validate website, privacy policy, and terms links for reachability/content signals
- Estimate approval likelihood and risk score
- Recommend prioritized pre-submission corrections
- Rewrite campaign description into a clearer approval-friendly version

## Screenshots

### Intake Form
![Intake Form](assets/screenshots/intake-form.svg)

### Compliance Result
![Compliance Result](assets/screenshots/compliance-result.svg)

## Architecture (Phase 1)

- `Intake Agent`
  - Structured input collection (CLI chat + Web form)
  - Required field validation (brand/campaign)
  - EIN and URL sanity checks

- `Compliance Intelligence Agent`
  - Rule-based compliance checks mapped to rejection risks
  - Website compliance verification (website/privacy/terms)
  - Risk scoring + approval probability
  - Correction suggestions + rewritten campaign summary

## Project Structure

- `src/campaign_copilot/models.py` - Intake and result models
- `src/campaign_copilot/validators.py` - Main validation engine
- `src/campaign_copilot/website_checks.py` - Live URL/policy compliance checks
- `src/campaign_copilot/scoring.py` - Risk and suggestion scoring
- `src/campaign_copilot/workflow.py` - Phase-1 orchestration
- `src/campaign_copilot/run_phase1.py` - CLI entrypoint
- `src/campaign_copilot/web_app.py` - Local web interface
- `tests/` - Unit tests

## Quick Start

```bash
cd /Users/manishnamana/Documents/Campaign
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Run (CLI)

```bash
PYTHONPATH=src python3 -m campaign_copilot.run_phase1 \
  --input examples/sample_input.json \
  --disable-crewai
```

Save full output report:

```bash
PYTHONPATH=src python3 -m campaign_copilot.run_phase1 \
  --input examples/sample_input.json \
  --output phase1_report.json \
  --disable-crewai
```

## Run (Interactive Chat Intake)

```bash
PYTHONPATH=src python3 -m campaign_copilot.run_phase1 \
  --chat-intake \
  --disable-crewai
```

## Run (Web App)

```bash
PYTHONPATH=src python3 -m campaign_copilot.web_app --host 127.0.0.1 --port 8787
```

Open: [http://127.0.0.1:8787](http://127.0.0.1:8787)

## Website Compliance Checks

By default, the validator visits:
- Brand website
- Privacy policy URL
- Terms URL

It checks:
- Link reachability/status
- Domain consistency
- Presence of policy/terms content signals
- Basic messaging disclosure signals for SMS compliance

Disable live link checks (offline mode):

```bash
PYTHONPATH=src python3 -m campaign_copilot.run_phase1 \
  --input examples/sample_input.json \
  --disable-crewai \
  --skip-website-link-check
```

## Security Notes

- No API keys are stored in this repository.
- Use `.env` locally only (ignored by git).
- `.env.example` is safe and contains placeholders.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## References

- [Bandwidth 10DLC Registration/Import Guide](https://www.bandwidth.com/support/en/articles/12823081-how-to-register-or-import-a-10dlc-campaign)
- [Bandwidth Common Campaign Rejections](https://www.bandwidth.com/support/en/articles/15038814-10dlc-registration-common-campaign-rejections)
- [The Campaign Registry](https://www.campaignregistry.com/)
