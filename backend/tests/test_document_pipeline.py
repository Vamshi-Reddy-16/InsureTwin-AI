from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.main import app


def pdf_bytes(text="Synthetic policy clause P-03"):
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.add_metadata({"/Phase3Test": str(uuid4())})
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_upload_validation_duplicate_and_demo_extraction():
    client = TestClient(app)
    content = pdf_bytes()
    first = client.post("/api/v1/documents/upload", files={"file": ("synthetic-phase3.pdf", content, "application/pdf")})
    assert first.status_code == 201
    document_id = first.json()["document"]["document_id"]
    duplicate = client.post("/api/v1/documents/upload", files={"file": ("synthetic-phase3.pdf", content, "application/pdf")})
    assert duplicate.status_code == 409
    extraction = client.post(f"/api/v1/documents/{document_id}/extract?mode=demo")
    assert extraction.status_code == 202
    extraction_id = extraction.json()["extraction_id"]
    job = client.get(f"/api/v1/extractions/{extraction_id}")
    assert job.status_code == 200
    assert job.json()["status"] == "succeeded"
    draft_id = job.json()["draft_id"]
    draft = client.get(f"/api/v1/policies/drafts/{draft_id}")
    assert draft.status_code == 200
    validated = client.post(f"/api/v1/policies/drafts/{draft_id}/validate")
    assert validated.status_code == 200
    assert validated.json()["status"] == "validated"
    approved = client.post(f"/api/v1/policies/drafts/{draft_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204


def test_invalid_pdf_is_rejected():
    client = TestClient(app)
    response = client.post("/api/v1/documents/upload", files={"file": ("not-a-policy.pdf", b"not a pdf", "application/pdf")})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_PDF_SIGNATURE"


def test_ai_capabilities_are_explicit_when_key_is_missing():
    capabilities = TestClient(app).get("/api/v1/ai/capabilities").json()
    assert capabilities["provider"] == "gemini"
    assert capabilities["demo_extraction"] is True
    assert capabilities["live_request_verified"] is False


def test_approved_policy_version_is_persisted_and_can_drive_engine():
    client = TestClient(app)
    content = pdf_bytes("versioned-policy")
    uploaded = client.post("/api/v1/documents/upload", files={"file": ("versioned-policy.pdf", content, "application/pdf")})
    document_id = uploaded.json()["document"]["document_id"]
    job = client.post(f"/api/v1/documents/{document_id}/extract?mode=demo")
    extraction = client.get(f"/api/v1/extractions/{job.json()['extraction_id']}").json()
    draft_id = extraction["draft_id"]
    assert client.post(f"/api/v1/policies/drafts/{draft_id}/validate").json()["status"] == "validated"
    approved = client.post(f"/api/v1/policies/drafts/{draft_id}/approve")
    assert approved.status_code == 200
    policy_id = approved.json()["executable_policy"]["policy_id"]
    versions = client.get(f"/api/v1/policies/{policy_id}/versions").json()["versions"]
    assert versions and versions[0]["approval_status"] == "approved"
    version_id = versions[0]["version_id"]
    estimate = {"estimate_id": "approved-version", "room_category": "Standard", "daily_room_cost_paise": 400000, "chargeable_days": 5, "line_items": [{"line_item_id": "room", "description": "Room", "category": "room", "amount_paise": 2000000}, {"line_item_id": "treatment", "description": "Treatment", "category": "treatment", "amount_paise": 12000000}, {"line_item_id": "consumables", "description": "Consumables", "category": "consumables", "amount_paise": 1000000}]}
    result = client.post("/api/v1/simulations/calculate", json={"approved_policy_version_id": version_id, "estimate": estimate})
    assert result.status_code == 200
    assert result.json()["estimated_insurer_contribution_paise"] + result.json()["estimated_patient_expense_paise"] == result.json()["total_hospital_expenses_paise"]
    assert client.delete(f"/api/v1/documents/{document_id}").status_code == 204


def test_documents_are_workspace_scoped_and_existing_workspaces_resume():
    alice = TestClient(app)
    alice_account = alice.post('/api/v1/auth/register', json={'display_name':'Policy Alice','email':f'alice-{uuid4().hex[:8]}@example.com','password':'Correct Horse Battery 12'})
    assert alice_account.status_code == 201
    content = pdf_bytes('workspace-scoped-policy')
    uploaded = alice.post('/api/v1/documents/upload', files={'file':('private-policy.pdf', content, 'application/pdf')})
    assert uploaded.status_code == 201
    document_id = uploaded.json()['document']['document_id']
    job = alice.post(f'/api/v1/documents/{document_id}/extract?mode=demo')
    assert job.status_code == 202
    draft_id = alice.get(f"/api/v1/extractions/{job.json()['extraction_id']}").json()['draft_id']

    duplicate = alice.post('/api/v1/documents/upload', files={'file':('private-policy-copy.pdf', content, 'application/pdf')})
    assert duplicate.status_code == 409
    assert duplicate.json()['detail']['document_id'] == document_id
    assert duplicate.json()['detail']['document']['document']['document_id'] == document_id
    library = alice.get('/api/v1/documents').json()['documents']
    assert [item['document']['document_id'] for item in library] == [document_id]
    workspace = alice.get(f'/api/v1/documents/{document_id}/workspace').json()
    assert workspace['draft_payload']['draft_id'] == draft_id

    bob = TestClient(app)
    bob_account = bob.post('/api/v1/auth/register', json={'display_name':'Policy Bob','email':f'bob-{uuid4().hex[:8]}@example.com','password':'Correct Horse Battery 12'})
    assert bob_account.status_code == 201
    assert bob.post('/api/v1/documents/upload', files={'file':('same-content.pdf', content, 'application/pdf')}).status_code == 201
    assert bob.get(f'/api/v1/documents/{document_id}/workspace').status_code == 403

    assert alice.delete(f'/api/v1/documents/{document_id}').status_code == 204


def test_synthetic_policy_and_claim_sample_catalog_is_searchable():
    client = TestClient(app)
    catalog = client.get('/api/v1/documents/samples')
    assert catalog.status_code == 200
    documents = {item['filename']: item for item in catalog.json()['documents']}
    assert len(documents) == 7
    assert documents['standard-health-insurance-policy.pdf']['kind'] == 'policy'
    assert documents['deluxe-hospital-bill.pdf']['kind'] == 'hospital_bill'
    response = client.get('/api/v1/documents/samples/standard-health-insurance-policy.pdf')
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('application/pdf')
    assert response.content.startswith(b'%PDF-')

