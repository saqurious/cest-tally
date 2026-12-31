"""Per-page PDF reading: the text layer, or page images for OCR and the preview."""
import io

import pdfplumber
import pypdfium2
from PIL import Image

from cest_tally.reading.rows import Word


def read_text_layer(pdf: bytes, min_chars: int) -> list[list[Word] | None]:
    """The words of each page, or None for a scanned page, which needs OCR.

    A page is a scan when it holds a picture and fewer than min_chars characters.
    """
    pages = []
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        for page in document.pages:
            words = [Word(w["text"], w["x0"], w["top"], w["x1"], w["bottom"])
                     for w in page.extract_words(x_tolerance_ratio=0.15)]
            is_scan = bool(page.images) and sum(len(w.text) for w in words) < min_chars
            pages.append(None if is_scan else words)
    return pages


def render_pages(pdf: bytes, dpi: int = 300) -> list[Image.Image]:
    """Render every page to an image, for OCR and the preview."""
    with pypdfium2.PdfDocument(pdf) as document:
        return [page.render(scale=dpi / 72).to_pil() for page in document]
