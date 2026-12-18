# Security policy

## Supported scope

InsureTwin AI is a local synthetic-data prototype. Report suspected security
issues privately to the repository owner rather than opening a public issue with
credentials, private documents or exploit details.

## Current protections

- Argon2id password hashing and revocable server-side sessions.
- HttpOnly cookies, SameSite behavior and CSRF headers for state changes.
- Server-side ownership checks for authenticated documents, claims, policy drafts,
  approved versions and conversations.
- Private runtime files excluded from Git and explicit consent before external AI
  document processing.

## Known limitations

Email verification/recovery, malware scanning, production PostgreSQL testing,
encrypted object storage, enterprise monitoring and full legacy-resource
migration are not complete. Do not use real medical records or treat this
prototype as production-secure or regulatory-certified.
