# Deployment manifests

`cloudrun/backend-service.yaml` is a proposed, synthetic-demo deployment shape
only. It has not been applied and contains placeholders. Before use, provide a
real Cloud SQL PostgreSQL migration, private Cloud Storage adapter, Secret
Manager secrets, HTTPS frontend origin, logging/alerting, rate limiting,
malware scanning and backup/restore procedures. Keep Cloud Run filesystem use
ephemeral and never use it as durable document storage.
