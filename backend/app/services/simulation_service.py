from app.engine.calculator import calculate
from app.engine.policy_validator import validate_policy
from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel
from app.models.result import CalculationResult


def validate(policy: PolicyModel):
    return validate_policy(policy)


def simulate(policy: PolicyModel, estimate: HospitalEstimate) -> CalculationResult:
    return calculate(policy, estimate)

