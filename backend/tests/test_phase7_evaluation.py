from evaluation.runner import financial_stress, mocked_tracks

def test_financial_stress_has_reproducible_invariants():
    result=financial_stress(1000)
    assert result["sample_size"]==1000
    assert result["invariant_pass_rate"]==1.0
    assert result["failures"]==0
    assert result["golden_cases"]=={"deluxe":{"insurer_paise":7200000,"patient_paise":9800000},"standard":{"insurer_paise":12600000,"patient_paise":2400000}}

def test_evaluation_dataset_sizes_are_meaningful_and_labelled():
    tracks=mocked_tracks()
    assert tracks["document_intelligence"]["dataset_size"]>=20
    assert tracks["agent"]["dataset_size"]>=30
    assert tracks["claim_audit"]["dataset_size"]>=30
    assert "not live" in tracks["agent"]["track"]
