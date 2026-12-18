from app.claims.models import ClaimAudit

def summarize(audit: ClaimAudit) -> dict:
    return {"total": len(audit.findings), "open": sum(x.review_status == "open" for x in audit.findings), "monetary": sum(x.contributes_to_reconciliation for x in audit.findings), "priority": sorted(audit.findings, key=lambda x: abs(x.difference_paise or 0), reverse=True)}
