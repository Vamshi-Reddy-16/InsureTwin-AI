from typing import Literal

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status, Request
from fastapi.responses import FileResponse

from app.core.config import settings
from app.schemas.document import DocumentUploadResponse
from app.schemas.extraction import ExtractionJob
from app.services.document_store import store
from app.services.documents.document_validator import DocumentValidationError, validate_pdf
from app.services.policy_intelligence_service import run_extraction
from app.auth.ownership import assign, require_owned, session_for

router = APIRouter(tags=["documents"])


@router.post("/v1/documents/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(request: Request, file: UploadFile = File(...)):
    content = await file.read(settings.document_max_size_bytes + 1)
    try:
        metadata = validate_pdf(content, file.filename or "document.pdf", file.content_type, settings.document_max_size_bytes, settings.document_max_pages)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail={"code": exc.code, "message": str(exc)}) from exc
    duplicate = store.duplicate_id(metadata.sha256)
    if duplicate:
        raise HTTPException(status_code=409, detail={"code": "DUPLICATE_DOCUMENT", "message": "This PDF has already been uploaded.", "document_id": duplicate})
    document = store.create_document(file.filename or "policy.pdf", file.content_type or "application/pdf", content, metadata)
    if (session := session_for(request)): assign("document", document.document_id, session["user_id"])
    return DocumentUploadResponse(document=document)


@router.get("/v1/documents/{document_id}")
def get_document(document_id: str, request: Request):
    require_owned(request,"document",document_id)
    record = store.get_document(document_id)
    if not record: raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document not found."})
    return record[0]


@router.get("/v1/documents/{document_id}/content")
def get_document_content(document_id: str, request: Request):
    require_owned(request,"document",document_id)
    record = store.get_document(document_id)
    if not record or not record[1].exists(): raise HTTPException(status_code=404, detail={"code": "DOCUMENT_NOT_FOUND", "message": "Document content not found."})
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

