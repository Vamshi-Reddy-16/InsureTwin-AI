# Phase 3 policy intelligence

## Workflow

```mermaid
flowchart LR
  U[PDF upload] --> V[Signature, MIME, size and page validation]
  V --> S[Local document store + SHA-256]
  S --> G[Gemini provider or labelled demo extractor]
  G --> X[Typed structured extraction]
  X --> E[Evidence and provenance review]
  E --> H[Human edits and approval]
  H --> P[Phase 2 policy validation]
  P --> D[Executable digital twin]
  D --> C[Deterministic simulation]
```

Uploaded documents are stored under `.runtime/documents` and are not exposed as public static files. Metadata, extraction jobs and drafts are stored in a local SQLite database. Deleting a document removes its stored PDF; local single-user authentication is intentionally deferred.

## Gemini configuration and Phase 3B verification

Set these backend environment variables:

```bash
export GEMINI_API_KEY="..."
export GEMINI_MODEL="gemini-3.5-flash-lite"
export GEMINI_TIMEOUT_SECONDS=90
export GEMINI_MAX_RETRIES=2
```

The official `google-genai` SDK is used through `GeminiProvider`. The provider sends the PDF as a PDF part, requests JSON with the Pydantic extraction schema, and applies bounded retries for transient failures. API keys never enter frontend code. Without a key, live extraction reports `GEMINI_NOT_CONFIGURED`; the UI offers a separate synthetic demo extraction for workflow testing.

Phase 3B checks key presence without logging its value and probes the configured model through the SDK when a key exists. Authentication, quota, unavailable-model, timeout and bounded-retry failures are reported explicitly; billing and infrastructure are never enabled automatically. In the current environment `GEMINI_API_KEY` was not configured, so no live request was attempted and no model was verified against an API project. No ground-truth policy PDF was present; the stored PDF is a blank parser fixture, so a field-level live accuracy claim would be invalid.

## Review boundary

Gemini output is an extraction draft. It is never an authoritative calculation. Each rule carries evidence, page reference, verification status and review requirements. A draft must have a supported executable policy and pass Phase 2 validation before approval. Unsupported or ambiguous conditions remain informational/manual-review items.

Provider quotes are checked against extracted source-page text. Missing quotes are downgraded to `not_found` and cannot silently become verified evidence. Inline edits retain the original extraction, append manual-edit history, rebuild the supported executable policy, and mark changed fields for review without fabricating replacement evidence.

Approved versions are persisted in SQLite with policy/version IDs, source document, timestamp, structured policy, provenance, manual edits and approval state. Approved rows are immutable. Simulation endpoints accept `approved_policy_version_id` and reject missing or unapproved versions; they do not silently fall back to the demo policy.

## Supported mapping

The Phase 2 executable profile accepts `ROOM_RENT_LIMIT`, `PROPORTIONATE_DEDUCTION`, `EXCLUDED_EXPENSE`, `TREATMENT_SUBLIMIT`, `DEDUCTIBLE`, `COPAYMENT`, and `REMAINING_COVERAGE_LIMIT`. Waiting periods, restoration benefits, network conditions, medical necessity and pre-existing disease determinations are not silently mapped into calculations.

## Testing

The automated suite covers PDF validation, duplicate detection, demo extraction, evidence consistency, draft validation/approval, SQLite version persistence, approved-policy engine selection, deletion, provider structured parsing, missing-key behavior, offline extraction evaluation cases, and all Phase 2 financial invariants. Live Gemini connectivity was not verified because the current environment has no key; the default test environment deliberately uses mocked provider responses. Frontend verification is `npm run lint`, 3 Vitest tests, and a successful Vite production build.

Supported editable values include sum insured and supported rule values for remaining coverage, room-rent limit, co-payment, deductible, exclusions, proportionate-deduction categories and treatment sub-limits when represented by the extraction schema. Waiting periods, restoration benefits, network conditions, medical necessity, pre-existing disease determinations and other unsupported conditions are not mapped into authoritative calculations.

