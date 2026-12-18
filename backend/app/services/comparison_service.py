from app.engine.calculator import calculate
from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel


def compare(policy: PolicyModel, estimates: list[HospitalEstimate]):
    results = [calculate(policy, estimate) for estimate in estimates]
    ranked = [result.simulation_id for result in sorted(results, key=lambda result: result.estimated_patient_expense_paise)]
    return results, ranked

