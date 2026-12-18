from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader


@dataclass(frozen=True)
class ValidatedDocument:
    sha256: str
    size_bytes: int
    page_count: int


class DocumentValidationError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def validate_pdf(content: bytes, filename: str, content_type: str | None, max_size: int, max_pages: int) -> ValidatedDocument:
    if not filename.lower().endswith(".pdf") or content_type not in {None, "", "application/pdf", "application/octet-stream"}:
        raise DocumentValidationError("UNSUPPORTED_DOCUMENT", "Only PDF documents with an application/pdf-compatible MIME type are supported.")
    if len(content) == 0:
        raise DocumentValidationError("EMPTY_DOCUMENT", "The uploaded document is empty.")
    if len(content) > max_size:
        raise DocumentValidationError("DOCUMENT_TOO_LARGE", f"The document exceeds the {max_size // (1024 * 1024)} MB limit.")
    if not content.startswith(b"%PDF-"):
        raise DocumentValidationError("INVALID_PDF_SIGNATURE", "The file does not contain a valid PDF signature.")
    try:
        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted:
            raise DocumentValidationError("ENCRYPTED_PDF", "Encrypted PDFs require local decryption before extraction.")
        page_count = len(reader.pages)
    except DocumentValidationError:
        raise
    except Exception as exc:
        raise DocumentValidationError("MALFORMED_PDF", "The document could not be parsed as a PDF.") from exc
    if page_count < 1:
        raise DocumentValidationError("EMPTY_PDF", "The PDF contains no pages.")
    if page_count > max_pages:
        raise DocumentValidationError("TOO_MANY_PAGES", f"The document exceeds the {max_pages}-page limit.")
    return ValidatedDocument(sha256=sha256(content).hexdigest(), size_bytes=len(content), page_count=page_count)

