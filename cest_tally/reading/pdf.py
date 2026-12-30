"""Per-page PDF reading: text layer if present, otherwise render for OCR."""
import pypdfium2
from PIL import Image


def page_text(pdf_path: str, page_index: int) -> str:
    """Return the text layer of one page (pdfplumber). Empty string if none."""
    raise NotImplementedError


def render_pages(pdf: bytes, dpi: int = 300) -> list[Image.Image]:
    """Render every page to an image, for OCR and the preview."""
    with pypdfium2.PdfDocument(pdf) as document:
        return [page.render(scale=dpi / 72).to_pil() for page in document]


def needs_ocr(text: str, min_chars: int) -> bool:
    """A page with fewer than min_chars characters is treated as a scan."""
    return len(text.strip()) < min_chars
