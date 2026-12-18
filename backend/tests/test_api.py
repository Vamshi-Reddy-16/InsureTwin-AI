import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health(): assert client.get('/api/health').json()['status'] == 'ok'
def test_policy_and_clauses():
    data = client.get('/api/v1/demo/policy').json()
    clauses = client.get('/api/v1/demo/policy/clauses').json()['clauses']
    assert data['sum_insured_paise'] == 50_000_000
    assert [c['id'] for c in clauses] == [f'P-0{i}' for i in range(1, 9)]
def test_scenario_reconciliation():
    scenarios = client.get('/api/v1/demo/scenarios').json()['scenarios']
    for s in scenarios:
        assert s['insurer_contribution_paise'] + s['patient_expense_paise'] == s['total_hospital_bill_paise']
def test_twin_integrity():
    twin = client.get('/api/v1/demo/digital-twin').json()
    ids = {n['id'] for n in twin['nodes']}
    assert ids >= {'policy', 'ratio-rule', 'insurer', 'patient'}
    assert all(a in ids and b in ids for a, b in twin['edges'])

