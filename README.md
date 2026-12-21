# InsureTwin AI

[![CI](https://github.com/Vamshi-Reddy-16/InsureTwin-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Vamshi-Reddy-16/InsureTwin-AI/actions/workflows/ci.yml)

**Clarity Before Care.** An agentic insurance digital twin for predictive healthcare expense simulation and evidence-based claim auditing.

InsureTwin AI turns complex policy language into inspectable financial rules, then reconciles reviewed hospital bills and settlement letters against an authoritative deterministic engine. It is a premium portfolio/research prototype built around evidence, uncertainty and neutral financial explanations.

## Current status

Implemented: Vite + React + TypeScript frontend, FastAPI backend, deterministic integer-paise financial engine, policy validation and React Flow twin, Gemini multimodal extraction with evidence review, immutable policy versions, Google ADK typed tools, policy/claim-scoped RAG, multilingual Copilot, review-first claim reconciliation, discrepancy findings, settlement deduction editor, grievance/report exports, Argon2id sessions and CSRF, ownership checks, consent records, reproducible Phase 7 evaluation, Docker/Compose preparation, CI workflows and a Research & Evaluation workspace.

Not implemented or unverified: automatic claim submission, legal or medical determinations, email recovery, malware scanning, production OCR quality, PostgreSQL integration, encrypted production storage, container execution on this host, and external deployment. Live AI is explicit and falls back only to clearly labelled deterministic/local retrieval behavior when unavailable. Phase 2 calculations remain authoritative and intentionally limited to `phase2-deterministic-v1`; claim audit snapshots use `phase5-claim-audit-v1`.

## Architecture

![InsureTwin AI evaluation dashboard](screenshots/phase7-evaluation-dashboard.png)

Detailed working and proposed architecture diagrams are in
[docs/architecture.md](docs/architecture.md).

```mermaid
flowchart LR
  Browser[React / Vite UI] -->|typed HTTP| API[FastAPI /api]
  API --> Repo[Synthetic fixture repository]
  Repo --> Policy[data/synthetic/policy.json]
  Repo --> Scenarios[data/synthetic/scenarios.json]
  Repo --> Twin[data/synthetic/digital_twin.json]
  UI[Policy, Twin, Simulator, Comparison] --> Browser
```

The JSON fixtures are the single source of truth for Phase 1. Money is represented as integer paise. Scenario arithmetic is verified in backend tests; the frontend consumes API data and only shows the same clearly labelled fallback fixture when the API cannot be reached.

Phase 2 adds a pure deterministic engine under `backend/app/engine/`. It validates typed rules, executes a documented order, creates a calculation trace, and asserts exact financial reconciliation. See [docs/phase2-engine.md](docs/phase2-engine.md).

Phase 3 adds local PDF validation/storage, SHA-256 duplicate detection, bounded official `google-genai` structured output integration, source-PDF evidence consistency checks, human editing with original extraction retention, draft validation/approval, immutable SQLite policy versions, approved-policy engine resolution, and the three-panel Policy Intelligence workspace. See [docs/phase3-policy-intelligence.md](docs/phase3-policy-intelligence.md). Live Gemini requires a backend-only `GEMINI_API_KEY`; synthetic demo extraction remains a separately labelled offline workflow.

## Synthetic policy

`InsureTwin Demonstration Health Policy` has clauses P-01 through P-08: ₹5,00,000 sum insured, ₹4,000 eligible daily room rent, 10% co-payment, ₹1,20,000 treatment charges, and ₹10,000 non-covered consumables. The fictional proportionate deduction rule applies the lesser of 1 or eligible room rent / actual room rent to specified treatment charges.

| Scenario | Total bill | Insurer | Patient |
|---|---:|---:|---:|
| Deluxe room | ₹1,70,000 | ₹72,000 | ₹98,000 |
| Eligible standard room | ₹1,50,000 | ₹1,26,000 | ₹24,000 |

Illustrative patient-expense difference: ₹74,000. These are fictional estimates, not guaranteed outcomes.

## Local development

Requirements: Python 3.12, Node.js 22 (the CI baseline) or the existing macOS Node.js 24 toolchain, and npm. Clone the repository and run commands from its root. Use your existing Python 3.12 environment; on the original macOS setup, activate the `insuretwin` Conda environment first.

**Terminal 1 — backend**

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — frontend (from the repository root)**

```bash
cd frontend
npm ci
npm run dev
```

Frontend: http://localhost:5173 · API docs: http://localhost:8000/docs · Health: http://localhost:8000/api/health

The synthetic demo and offline evaluation do not require Gemini credentials. Live extraction is optional and requires backend-only configuration and explicit consent. Do not commit `.env` files or real policy documents.

For the original macOS environment, the helper scripts and Makefile use the existing Conda interpreter by default. `./scripts/setup.sh` also accepts an `INSURETWIN_PYTHON` override. Docker Compose is available through `docker compose up --build` when Docker is installed; container execution remains unverified on the original host. See [docs/deployment.md](docs/deployment.md).

Phase 2 endpoints: `POST /api/v1/policies/validate`, `POST /api/v1/simulations/calculate`, `POST /api/v1/simulations/compare`, `POST /api/v1/simulations/sensitivity`, `GET /api/v1/engine/capabilities`.

Phase 5 claim endpoints: `POST/GET /api/v1/claims`, `GET/PATCH/DELETE /api/v1/claims/{claim_id}`, `POST /api/v1/claims/{claim_id}/documents`, `PATCH /api/v1/claims/{claim_id}/review`, `POST /api/v1/claims/{claim_id}/validate`, `POST /api/v1/claims/{claim_id}/approve`, `POST /api/v1/claims/{claim_id}/audit`, `GET /api/v1/claims/{claim_id}/audits`, `GET /api/v1/claims/{claim_id}/report`, and `POST /api/v1/claims/{claim_id}/grievance-draft`. Financial inputs must be reviewed and approved before audit execution.

Phase 5B adds `POST /api/v1/claims/{claim_id}/extract` with explicit Gemini consent, `GET /api/v1/claims/{claim_id}/report.csv`, and `GET /api/v1/claims/{claim_id}/report/print`. See [docs/phase5b-completion.md](docs/phase5b-completion.md) for actual live verification and remaining blockers.

Phase 5C completes the local claim workspace with persisted policy selection, editable grievance drafts, React Flow audit visualization, saved-simulation comparison, benchmark edge-case coverage and terminal Playwright screenshots. See [docs/phase5c-completion.md](docs/phase5c-completion.md).

## Verification

Run each block from the repository root with the Python 3.12 environment active. These commands mirror the core offline CI checks:

```bash
(cd backend && python -m pytest -q && python -m evaluation.runner)
(cd frontend && npm run lint && npm test -- --run && npm run build)
```

See [CI workflow](.github/workflows/ci.yml) for dependency auditing and credential scanning.

## Roadmap

1. Phase 1: Premium UI, foundation and synthetic demonstration.
2. Phase 2: Deterministic financial calculation engine and executable twin.
3. Phase 3: Gemini multimodal extraction and structured interpretation.
4. Phase 4: Google ADK orchestration, tools, RAG, evidence verification and financial copilot.
5. Phase 5: Post-hospitalization claim auditing and discrepancy detection (implemented as a local synthetic/review-first vertical slice; see [docs/phase5-claim-auditing.md](docs/phase5-claim-auditing.md)).
6. Phase 6: Authentication, persistence, privacy and production integration.
7. Phase 7: Comprehensive financial, AI and agent evaluation.
8. Phase 8: Deployment, GitHub documentation and portfolio presentation.

## Privacy and limitations

The demo uses fictional policy data and does not require real medical records. A
local authenticated workspace is available, but the application is not
production-secure multi-user software. Uploaded PDFs are stored privately and
are transmitted to Gemini only after explicit live-extraction consent.
Simulation and audit results are illustrative and not financial or medical
advice; actual coverage depends on the applicable policy and insurer
confirmation. See [AGENTS.md](AGENTS.md) for development rules.

## Phase 6 security

Phase 6 adds Argon2id account registration, HTTP-only server-side sessions,
CSRF protection, user-owned authenticated claims/documents, consent records,
account export/deletion, security headers and a premium sign-in/registration
surface. Local SQLite migrations are applied automatically; PostgreSQL remains
an unverified future target. Existing unowned records are synthetic demo data,
not assigned to the first account. See [docs/phase6-security.md](docs/phase6-security.md).

## Phase 7 evaluation

Run the reproducible offline evaluation suite with:

```bash
cd backend
python -m evaluation.runner
```

The Research & Evaluation workspace reads the saved results. The offline suite
uses synthetic data, fixed seeds and no external AI calls. See
[docs/evaluation-methodology.md](docs/evaluation-methodology.md) and
[docs/evaluation-results.md](docs/evaluation-results.md).

## Portfolio walkthrough

Follow [docs/demo-walkthrough.md](docs/demo-walkthrough.md) for a reproducible
provider-free demonstration. Selected UI evidence is available in the
`screenshots/` directory, including Policy Intelligence, Digital Twin, Copilot,
Claim Auditor, authentication and evaluation surfaces.

## Security and privacy

Authenticated private resources use server-side ownership records, Argon2id
passwords, revocable sessions and CSRF protection. Uploaded documents stay in
private local runtime storage and leave the application only after explicit
consent. This is not production-secure or regulatory-certified software; see
[SECURITY.md](SECURITY.md) and [docs/security-assessment.md](docs/security-assessment.md).

## Release

The current release is an honest synthetic-data prototype (`1.0.0-prototype`).
See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md). No
open-source license has been selected.
