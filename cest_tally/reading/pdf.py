"""Per-page PDF reading: text layer if present, otherwise render for OCR."""


def page_text(pdf_path: str, page_index: int) -> str:
    """Return the text layer of one page (pdfplumber). Empty string if none."""
    raise NotImplementedError


def render_page(pdf_path: str, page_index: int, dpi: int = 300):
    """Render one page to a PIL image (pypdfium2) for OCR."""
    raise NotImplementedError


def needs_ocr(text: str, min_chars: int) -> bool:
    """A page with fewer than min_chars characters is treated as a scan."""
    return len(text.strip()) < min_chars
