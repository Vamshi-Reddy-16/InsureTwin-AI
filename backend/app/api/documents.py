from typing import Literal

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status, Request
from pydantic import BaseModel
from fastapi.responses import FileResponse
from pathlib import Path

from app.core.config import settings
from app.schemas.document import DocumentUploadResponse
from app.schemas.extraction import ExtractionJob
from app.services.document_store import store
from app.services.documents.document_validator import DocumentValidationError, validate_pdf
from app.services.policy_intelligence_service import run_extraction
from app.auth.ownership import assign, require_owned, session_for

router = APIRouter(tags=["documents"])
PROJECT_ROOT = Path(__file__).resolve().parents[3]
SAMPLE_FILES = {
    "standard-health-insurance-policy.pdf": "policy",
    "premium-health-insurance-policy.pdf": "policy",
    "family-floater-policy.pdf": "policy",
    "complex-health-insurance-policy.pdf": "policy",
    "deluxe-hospital-bill.pdf": "hospital_bill",
    "deluxe-settlement-52000.pdf": "settlement_letter",
    "deluxe-settlement-72000.pdf": "settlement_letter",
}


class DemoResetRequest(BaseModel):
    confirmation: str


def _user_id(request: Request) -> str | None:
    session = session_for(request)
    return session["user_id"] if session else None


@router.post("/v1/documents/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(request: Request, file: UploadFile = File(...)):
    content = await file.read(settings.document_max_size_bytes + 1)
    try:
        metadata = validate_pdf(content, file.filename or "document.pdf", file.content_type, settings.document_max_size_bytes, settings.document_max_pages)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail={"code": exc.code, "message": str(exc)}) from exc
    session = session_for(request)
    user_id = session["user_id"] if session else None
    duplicate = store.duplicate_id_for_user(metadata.sha256, user_id)
    if duplicate:
        existing = store.document_state(duplicate, user_id)
        raise HTTPException(status_code=409, detail={"code": "DUPLICATE_DOCUMENT", "message": "This PDF is already in your document library.", "document_id": duplicate, "document": existing})
    document = store.create_document(file.filename or "policy.pdf", file.content_type or "application/pdf", content, metadata)
    if session: assign("document", document.document_id, session["user_id"])
    return DocumentUploadResponse(document=document)


@router.get("/v1/documents")
def list_documents(request: Request):
    return {"documents": store.list_documents(_user_id(request)), "scope": "authenticated_workspace" if _user_id(request) else "synthetic_demo"}


@router.get("/v1/documents/samples")
def list_sample_documents():
    return {"documents": [{"filename": name, "kind": kind, "download_url": f"/api/v1/documents/samples/{name}"} for name, kind in SAMPLE_FILES.items()]}


@router.get("/v1/documents/samples/{filename}")
def get_sample_document(filename: str):
    if filename not in SAMPLE_FILES:
        raise HTTPException(status_code=404, detail={"code": "SAMPLE_NOT_FOUND", "message": "Synthetic sample document not found."})
    directory = PROJECT_ROOT / "data" / "synthetic" / ("policy-fixtures" if SAMPLE_FILES[filename] == "policy" else "claim-fixtures")
    path = directory / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail={"code": "SAMPLE_NOT_FOUND", "message": "Synthetic sample document is unavailable."})
    return FileResponse(path, media_type="application/pdf", filename=filename, content_disposition_type="inline")


@router.get("/v1/documents/{document_id}/workspace")
def get_document_workspace(document_id: str, request: Request):
    require_owned(request, "document", document_id)
    state = store.document_state(document_id, _user_id(request))
    if not state:
        raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document not found in this workspace."})
    extraction = store.get_extraction(state["document"]["extraction_id"]) if state["document"].get("extraction_id") else None
    draft = store.get_draft(extraction.draft_id) if extraction and extraction.draft_id else None
    return {**state, "extraction": extraction.model_dump(mode="json") if extraction else state["extraction"], "draft_payload": draft.model_dump(mode="json") if draft else None}


@router.post("/v1/documents/demo/reset")
def reset_demo_documents(payload: DemoResetRequest):
    if payload.confirmation != "RESET_SYNTHETIC_DEMO":
        raise HTTPException(status_code=400, detail={"code": "RESET_CONFIRMATION_REQUIRED", "message": "Type RESET_SYNTHETIC_DEMO to remove unowned synthetic demo documents."})
    return {"deleted_count": store.reset_unowned_demo_documents(), "scope": "unowned_synthetic_demo_only"}


@router.get("/v1/documents/{document_id}")
def get_document(document_id: str, request: Request):
    require_owned(request,"document",document_id)
    record = store.get_document(document_id)
    if not record or record[0].status == "deleted": raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document not found."})
    return record[0]


@router.get("/v1/documents/{document_id}/content")
def get_document_content(document_id: str, request: Request):
    require_owned(request,"document",document_id)
    record = store.get_document(document_id)
    if not record or record[0].status == "deleted" or not record[1].exists(): raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document content not found."})
    return FileResponse(record[1], media_type="application/pdf", filename=record[0].original_filename, content_disposition_type="inline")


@router.delete("/v1/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, request: Request):
    require_owned(request,"document",document_id)
    if not store.get_document(document_id): raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document not found."})
    store.mark_deleted(document_id)


@router.post("/v1/documents/{document_id}/extract", response_model=ExtractionJob, status_code=status.HTTP_202_ACCEPTED)
def extract_document(document_id: str, background_tasks: BackgroundTasks, request: Request, mode: Literal["auto", "demo"] = "auto"):
    require_owned(request,"document",document_id)
    if not store.get_document(document_id): raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document not found."})
    job = store.create_extraction(document_id, "demo" if mode == "demo" else "gemini", "synthetic-fixture" if mode == "demo" else settings.gemini_model)
    background_tasks.add_task(run_extraction, store, job.extraction_id, document_id, mode)
    return job


@router.get("/v1/extractions/{extraction_id}", response_model=ExtractionJob)
def get_extraction(extraction_id: str, request: Request):
    job = store.get_extraction(extraction_id)
    if not job: raise HTTPException(status_code=404, detail={"code": "EXTRACTION_NOT_FOUND", "message": "Extraction job not found."})
    require_owned(request,"document",job.document_id)
    return job

