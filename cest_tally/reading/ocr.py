"""OCR: PaddleOCR (Latin model) first, Tesseract as fallback."""


def read_image(image):
    """Return words with positions: list of (text, x0, y0, x1, y1, confidence)."""
    raise NotImplementedError


def rebuild_rows(words, row_group_factor: float = 0.5):
    """Group words into rows from their positions (half a line height by default)."""
    raise NotImplementedError
