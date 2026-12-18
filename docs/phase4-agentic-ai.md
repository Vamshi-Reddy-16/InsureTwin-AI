# Phase 4 agentic financial intelligence

Phase 4 adds a bounded Google ADK orchestrator around the existing deterministic engine. The model explains verified evidence and selects from typed tools; it does not calculate authoritative money, approve policies, mutate policy versions, or access arbitrary files.

```mermaid
flowchart LR
  Q[Copilot request] --> C[Server-validated context]
  C --> R[Policy-scoped hybrid retrieval]
  C --> T[Typed deterministic tools]
  T --> E[Phase 2 engine]
  R --> V[Exact citation verifier]
  E --> F[Authorized financial facts]
  V --> A[ADK root orchestrator]
  F --> A
  A --> G[Grounded response validator]
  G --> O[Structured response or safe fallback]
```

## Implemented

- `google-adk==2.17.0`, `google-genai==3.11.1`, FastAPI `0.168.2`, and Pydantic `2.14.4` are pinned in `backend/requirements.txt`.
- `LlmAgent`, `Runner`, and `InMemorySessionService` are used by `backend/app/agents/runtime.py`.
- Policy, financial, evidence and limitation tools are typed Python functions with bounded inputs.
- Conversations and messages persist in local SQLite; active policy context is updated explicitly and deleted documents are rejected.
- `POST /api/v1/ai/conversations/{id}/messages` is non-streaming. `/stream` emits actual request, retrieval, tool-completion and final-response events.
- The compact contextual copilot appears on application routes; `/app/copilot` is the full three-panel workspace.
- English, Telugu and Hindi response modes preserve clause IDs and numerical facts.

## Live verification

On the configured synthetic project, `gemini-3.5-flash-lite` completed a P-04 retrieval question with five verified citations, a Deluxe Room calculation through `calculate_expenses` (₹72,000 insurer, ₹98,000 patient), and a scenario comparison through `compare_scenarios` (Deluxe ₹72,000/₹98,000 versus Standard ₹1,26,000/₹24,000).

The root runtime executes deterministic tools before ADK composition so tool results remain available when the provider is unavailable. Live ADK composition then uses the verified context. If it fails, the response falls back to a deterministic explanation and records provider status; it never fabricates agent activity.

## Limits

This is a local single-user prototype. It has no production authentication, medical suitability logic, claims workflow, cloud deployment, or guarantee of free-tier availability. Approved policy versions remain the only executable non-demo policy scope.

