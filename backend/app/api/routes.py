from fastapi import APIRouter, HTTPException, Request

from app.api.schemas import CalculationRequest, ComparisonRequest, ComparisonResponse, PolicyValidationRequest, SensitivityRequest, SensitivityResponse, SensitivityPoint
from app.engine.calculator import ENGINE_VERSION
from app.engine.policy_validator import SUPPORTED_ORDER
from app.models.policy import RuleType
from app.repositories.demo_repository import digital_twin, estimate_from_scenario, policy, policy_model, scenarios
from app.services.comparison_service import compare
from app.services.sensitivity_service import sensitivity
from app.services.simulation_service import simulate, validate
from app.auth.ownership import require_owned, claim_owner, session_for
from app.services.document_store import store

router = APIRouter()

@router.get("/health")
def health():
    return {"status": "ok", "service": "insuretwin-api", "mode": "synthetic-demonstration"}

@router.get("/health/ready")
def readiness():
    from app.core.migrations import connect
    try:
        with connect() as db: db.execute("SELECT 1")
        return {"status":"ready","database":"ok","storage":"ok","configuration":"loaded"}
    except Exception:
        raise HTTPException(status_code=503, detail={"code":"NOT_READY","message":"The service is not ready."})

@router.get("/v1/demo/policy")
def get_policy(): return policy()

@router.get("/v1/demo/scenarios")
def get_scenarios(): return scenarios()

@router.get("/v1/demo/policy/clauses")
def get_clauses(): return {"policy_id": policy()["id"], "clauses": policy()["clauses"]}

@router.get("/v1/demo/policy/model")
def get_policy_model(): return policy_model()

@router.get("/v1/demo/digital-twin")
def get_digital_twin(): return digital_twin()


@router.post("/v1/policies/validate")
def validate_policy_endpoint(request: PolicyValidationRequest):
    return validate(request.policy)


def _resolve_policy(policy_input, use_demo: bool, approved_policy_version_id: str | None = None, request: Request | None = None):
    if use_demo:
        return policy_model()
    if approved_policy_version_id:
        if request is not None: require_owned(request,"policy_version",approved_policy_version_id)
        version = store.get_policy_version(approved_policy_version_id)
        if not version:
            raise HTTPException(status_code=422, detail={"code": "APPROVED_POLICY_REQUIRED", "message": "The selected policy version is not approved or no longer exists."})
        return version.structured_policy_data
    if policy_input is None:
        raise HTTPException(status_code=422, detail={"code": "POLICY_REQUIRED", "message": "Provide a policy or set use_demo_policy=true."})
    return policy_input


@router.post("/v1/simulations/calculate")
def calculate_simulation(request: CalculationRequest, http_request: Request):
    try:
        return simulate(_resolve_policy(request.policy, request.use_demo_policy, request.approved_policy_version_id, http_request), request.estimate)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "CALCULATION_UNSUPPORTED", "message": str(exc)}) from exc


@router.post("/v1/simulations/compare", response_model=ComparisonResponse)
def compare_simulations(request: ComparisonRequest, http_request: Request):
    try:
        results, ranked = compare(_resolve_policy(request.policy, request.use_demo_policy, request.approved_policy_version_id, http_request), request.estimates)
        return ComparisonResponse(results=results, ranked_by_patient_expense_simulation_ids=ranked)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "COMPARISON_UNSUPPORTED", "message": str(exc)}) from exc


@router.post("/v1/simulations/sensitivity", response_model=SensitivityResponse)
def sensitivity_simulation(request: SensitivityRequest, http_request: Request):
    if any(value < 0 for value in request.values) or request.variable == "copayment_percent" and any(value > 100 for value in request.values):
        raise HTTPException(status_code=422, detail={"code": "INVALID_SENSITIVITY_RANGE", "message": "Sensitivity values must be bounded non-negative values; co-payment must be 0–100."})
    try:
        points = sensitivity(_resolve_policy(request.policy, request.use_demo_policy, request.approved_policy_version_id, http_request), request.baseline_estimate, request.variable, request.values)
        return SensitivityResponse(variable=request.variable, points=[SensitivityPoint(**point) for point in points], breakpoints=[])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "SENSITIVITY_UNSUPPORTED", "message": str(exc)}) from exc


@router.get("/v1/engine/capabilities")
def engine_capabilities():
    return {
        "engine_version": ENGINE_VERSION,
        "calculation_profile": "fictional-proportionate-v1",
        "currency": "INR",
        "storage_unit": "paise",
        "rounding_policy": "ROUND_HALF_UP at exact paise boundaries; ratio-derived paise use nearest paise.",
        "supported_rule_types": [rule.value for rule in RuleType],
        "supported_execution_order": {rule.value: order for rule, order in SUPPORTED_ORDER.items()},
        "unsupported_conditions": ["waiting periods", "restoration benefits", "network-dependent coverage", "pre-existing disease conditions", "medical necessity determination"],
    }

