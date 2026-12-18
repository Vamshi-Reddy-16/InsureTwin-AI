# Technical architecture

## Overall system

```mermaid
flowchart LR
  UI[React/Vite UI] --> API[FastAPI /api]
  API --> AUTH[Argon2id sessions + CSRF]
  API --> DB[(SQLite local repository)]
  API --> STORE[Private document storage]
  API --> ENGINE[Deterministic integer-paise engine]
  API --> AI[Gemini / Google ADK optional]
  AI --> RAG[Claim/policy-scoped lexical or hybrid RAG]
  ENGINE --> AUDIT[Immutable claim audit snapshot]
```

## Document and policy lifecycle

```mermaid
flowchart LR
  Upload[Validated PDF/image] --> Consent[Explicit AI consent]
  Consent --> Extract[Gemini structured extraction or demo fixture]
  Extract --> Evidence[Source evidence verification]
  Evidence --> Review[Human correction and review]
  Review --> Approve[Immutable approved policy version]
  Approve --> Index[Scoped retrieval index]
```

## Financial and claim audit flow

```mermaid
flowchart LR
  Bill[Reviewed hospital bill] --> Reconcile[Deterministic reconciliation]
  Policy[Approved policy version] --> Reconcile
  Settlement[Reviewed settlement] --> Reconcile
  Reconcile --> Expected[Expected insurer/patient amounts]
  Settlement --> Actual[Approved/paid/pending amounts]
  Expected --> Findings[Neutral discrepancy findings]
  Actual --> Findings
  Findings --> Draft[Editable clarification draft]
```

## Agent and retrieval boundaries

```mermaid
flowchart TD
  Question[User question] --> Context[Authenticated claim/policy context]
  Context --> Tools[Typed ADK tools]
  Tools --> Engine[Authoritative financial engine]
  Tools --> Evidence[Owner-filtered evidence retrieval]
  Engine --> Grounded[Verified financial facts]
  Evidence --> Grounded
  Grounded --> Answer[Grounded response with citations]
```

## Authentication and ownership

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant S as Session DB
  B->>A: Register/login
  A->>S: Store token digest + CSRF digest
  A-->>B: HttpOnly session cookie + CSRF cookie
  B->>A: Resource request + CSRF header
  A->>S: Resolve user and ownership
  S-->>A: Allow or 403
  A-->>B: Resource or sanitized error
```

## Proposed deployment

```mermaid
flowchart LR
  CDN[Static frontend/CDN] --> RUN[Cloud Run API]
  RUN --> SQL[(Cloud SQL PostgreSQL - proposed/unverified)]
  RUN --> GCS[(Private Cloud Storage - proposed/unverified)]
  RUN --> SM[Secret Manager]
  RUN --> GEM[Gemini API]
```

The last diagram is proposed infrastructure only. No cloud resources were
created and local SQLite remains the only verified persistence mode.
