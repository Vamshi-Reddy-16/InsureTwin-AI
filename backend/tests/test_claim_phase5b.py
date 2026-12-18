from pathlib import Path

from fastapi.testclient import TestClient

from app.claims.extraction import HospitalBillExtraction, ExtractedBillLine, SettlementExtraction, validate_bill_extraction, validate_settlement_extraction
from app.main import app

client = TestClient(app)

def test_extraction_validation_requires_reconciliation():
    bill = validate_bill_extraction(HospitalBillExtraction(gross_bill_paise=1000, line_items=[ExtractedBillLine(line_item_id="1", description="room", amount_paise=900)]))
    assert "Line-item totals do not match the declared gross bill." in bill.validation_errors
    settlement = validate_settlement_extraction(SettlementExtraction(approved_amount_paise=100, paid_amount_paise=200))
    assert "Paid amount cannot exceed approved amount." in settlement.validation_errors

def test_claim_report_csv_and_printable_report():
    created = client.post("/api/v1/claims", json={"title":"Phase 5B export test","claim_reference":"EXPORT-001"}).json()
    claim_id = created["claim_id"]
    bill = {"room_category":"Deluxe Room","daily_room_tariff_paise":800000,"chargeable_days":5,"line_items":[{"line_item_id":"room","description":"Room","category":"room","amount_paise":4000000,"review_status":"approved"},{"line_item_id":"treatment","description":"Treatment","category":"treatment","amount_paise":12000000,"amount_paise":12000000,"review_status":"approved"},{"line_item_id":"consumables","description":"Consumables","category":"consumables","amount_paise":1000000,"review_status":"approved"}],"gross_bill_paise":17000000,"final_net_bill_paise":17000000,"review_status":"approved"}
    settlement = {"approved_amount_paise":5200000,"paid_amount_paise":5200000,"payment_status":"paid","review_status":"approved"}
    assert client.patch(f"/api/v1/claims/{claim_id}/review", json={"hospital_bill":bill,"settlement":settlement,"human_review_status":"approved"}).status_code == 200
    audit = client.post(f"/api/v1/claims/{claim_id}/audit").json()
    assert audit["settlement_difference_paise"] == 2000000
    csv_response = client.get(f"/api/v1/claims/{claim_id}/report.csv")
    assert csv_response.status_code == 200 and "finding_id" in csv_response.text and "AMOUNT_MISMATCH" in csv_response.text
    print_response = client.get(f"/api/v1/claims/{claim_id}/report/print")
    assert print_response.status_code == 200 and "Print / Save as PDF" in print_response.text and "EXPORT-001" in print_response.text

def test_policy_version_mismatch_is_rejected():
    response = client.post("/api/v1/claims", json={"title":"Mismatch","approved_policy_id":"insuretwin-demo-policy","approved_policy_version_id":"version-does-not-exist"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "POLICY_CLAIM_MISMATCH"
