"""OCR: PaddleOCR (Latin model) first, Tesseract as fallback."""
from cest_tally.reading.rows import Word


def read_image(image) -> list[Word]:
    raise NotImplementedError
