# Deployment preparation

## Local Docker

Docker is not installed on the development host used for Phase 8, so the
Dockerfiles and Compose configuration were prepared but not locally executed.
Once Docker is available:

```bash
docker compose up --build
curl --fail http://localhost:8000/api/health/ready
```

Compose uses a private named volume for the SQLite database and documents. This
is suitable only for local synthetic demonstration. Do not use ephemeral Cloud
Run filesystems for durable SQLite or private uploads.

## Proposed Cloud Run shape (not deployed)

The backend can be built as a Cloud Run service from `backend/Dockerfile`.
Gemini credentials should be injected from Secret Manager, never from an image,
GitHub variable or source file. HTTPS, an explicit frontend origin allow-list,
secure cookies, request limits, rate limiting and structured logs are required.
Durable deployment requires Cloud SQL PostgreSQL (after repository compatibility
testing) and private Cloud Storage with lifecycle, encryption, backup and malware
scanning controls. The frontend can be hosted as a static Cloud Storage/CDN
site or a separate container service with `VITE_API_BASE_URL` set at build time.

No cloud resources were created, billing was not enabled, and this configuration
must remain synthetic-demo-only until storage, database, privacy and operational
controls are verified.
