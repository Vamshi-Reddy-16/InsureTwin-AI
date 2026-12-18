from io import BytesIO

from pypdf import PdfReader


def extract_page_text(content: bytes) -> list[str]:
    reader = PdfReader(BytesIO(content), strict=False)
    return [(page.extract_text() or "") for page in reader.pages]

