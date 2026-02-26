# Campaign Compliance AI Agent (Phase 1)

Phase 1 implements a **Campaign Registration Co-Pilot** with two components:

- Intake Agent: collects and validates required brand + campaign fields.
- Compliance Intelligence Agent: predicts approval risk and suggests corrections before submission.

This version intentionally stops before API submission and monitoring loops.

## What is implemented

- Structured intake schema for brand + campaign data
- Rule checks mapped to known 10DLC rejection patterns
- Risk scoring + approval probability estimate
- Prioritized correction suggestions (blocking vs advisory)
- Campaign description rewrite for stronger approval posture
- Optional CrewAI two-agent orchestration on top of deterministic checks

## Sources encoded in rule engine

- [Bandwidth 10DLC registration/import guide](https://www.bandwidth.com/support/en/articles/12823081-how-to-register-or-import-a-10dlc-campaign)
- [Bandwidth common campaign rejections](https://www.bandwidth.com/support/en/articles/15038814-10dlc-registration-common-campaign-rejections)
- [TCR campaign object guide](https://developer.campaignregistry.com/cadp/the-campaign-object)
- [TCR quick start guide](https://developer.campaignregistry.com/cadp/quick-start-guide)

## Project structure

- `src/campaign_copilot/models.py`: intake/report schemas
- `src/campaign_copilot/validators.py`: deterministic rule checks
- `src/campaign_copilot/scoring.py`: risk + suggestions + rewrite
- `src/campaign_copilot/workflow.py`: phase-1 orchestration + CrewAI agents
- `src/campaign_copilot/run_phase1.py`: CLI entry point
- `tests/test_phase1.py`: unit tests

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
python -m campaign_copilot.run_phase1 --input examples/sample_input.json
```

Save full report JSON:

```bash
python -m campaign_copilot.run_phase1 \
  --input examples/sample_input.json \
  --output phase1_report.json
```

Force CrewAI run (requires model/API setup):

```bash
python -m campaign_copilot.run_phase1 --input examples/sample_input.json --force-crewai
```

Disable CrewAI and use deterministic engine only:

```bash
python -m campaign_copilot.run_phase1 --input examples/sample_input.json --disable-crewai
```

Disable live website validation (offline mode):

```bash
python -m campaign_copilot.run_phase1 \
  --input examples/sample_input.json \
  --disable-crewai \
  --skip-website-link-check
```

Interactive chat-style intake:

```bash
python -m campaign_copilot.run_phase1 --chat-intake --disable-crewai
```

Save the intake payload collected from chat:

```bash
python -m campaign_copilot.run_phase1 \
  --chat-intake \
  --save-intake intake_payload.json \
  --output phase1_report.json \
  --disable-crewai
```

Browser UI (form-based intake):

```bash
PYTHONPATH=src python3 -m campaign_copilot.web_app --port 8787
```

Then open [http://127.0.0.1:8787](http://127.0.0.1:8787), enter brand/campaign values, and click `Analyze Compliance`.

By default, the validator will visit your `website`, `privacy policy`, and `terms` links and check they are reachable and policy pages include expected compliance disclosures. Use `--skip-website-link-check` in CLI or web app startup if you need offline behavior.

## Input schema (summary)

Top-level JSON:

- `brand`: legal identity + contact + website + terms/privacy
- `campaign`: use case + description + CTA + opt-in workflow + sample messages

Use `examples/sample_input.json` as a template.

## Next phases (not yet implemented)

- Submission agent (TCR API + CSP integrations)
- Monitoring/self-healing loop (vetting drops, feedback, spam signals)
