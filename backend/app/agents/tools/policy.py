from __future__ import annotations

from typing import Any

from app.repositories.demo_repository import policy, policy_model
from app.services.document_store import store
from app.auth.ownership import claim_owner


def get_active_policy(approved_policy_version_id: str | None = None, use_demo_policy: bool = False) -> dict[str, Any]:
    """Return only the requested approved policy or explicitly selected synthetic demo policy."""
    if use_demo_policy:
        model = policy_model()
        return {"policy_id": model.policy_id, "policy_name": model.policy_name, "version_id": "demo", "clauses": model.clauses, "rules": [rule.model_dump(mode="json") for rule in model.rules], "provenance": model.provenance}
    if not approved_policy_version_id:
        raise ValueError("An approved policy version is required for policy retrieval.")
    if claim_owner("policy_version", approved_policy_version_id):
        raise ValueError("This private policy requires an authenticated agent context and cannot be accessed by an unscoped tool call.")
    version = store.get_policy_version(approved_policy_version_id)
    if not version:
        raise ValueError("The selected policy version is not approved or no longer exists.")
    model = version.structured_policy_data
    return {"policy_id": model.policy_id, "policy_name": model.policy_name, "version_id": version.version_id, "clauses": model.clauses, "rules": [rule.model_dump(mode="json") for rule in model.rules], "provenance": model.provenance}


def get_policy_clause(clause_id: str, approved_policy_version_id: str | None = None, use_demo_policy: bool = False) -> dict[str, Any]:
    """Return one clause only from the active approved policy scope."""
    active = get_active_policy(approved_policy_version_id, use_demo_policy)
    clause = next((item for item in active["clauses"] if item.get("id") == clause_id), None)
    if not clause:
        raise ValueError("The clause was not found in the active policy scope.")
    return {"policy_id": active["policy_id"], "policy_version_id": active["version_id"], "clause": clause}


def get_supported_rule_types() -> dict[str, Any]:
    return {"supported_rule_types": ["ROOM_RENT_LIMIT", "PROPORTIONATE_DEDUCTION", "EXCLUDED_EXPENSE", "TREATMENT_SUBLIMIT", "DEDUCTIBLE", "COPAYMENT", "REMAINING_COVERAGE_LIMIT"]}


def get_policy_limitations(approved_policy_version_id: str | None = None, use_demo_policy: bool = False) -> dict[str, Any]:
    active = get_active_policy(approved_policy_version_id, use_demo_policy)
    return {"policy_id": active["policy_id"], "unsupported_conditions": ["waiting periods", "restoration benefits", "network-dependent coverage", "medical necessity determination", "pre-existing disease determination"], "note": "These conditions are not silently inferred or included in authoritative calculations."}

