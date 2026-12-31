"""OCR for scans and photos: PaddleOCR's models, run by RapidOCR."""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageOps
from rapidocr import RapidOCR

from cest_tally.reading.rows import Word


@lru_cache(maxsize=1)
def _engine() -> RapidOCR:
    return RapidOCR(params={"Global.log_level": "error"})


def read_image(image: Image.Image) -> list[Word]:
    """The text on a photo or scanned page, with positions as if the page lay flat."""
    pixels = np.array(ImageOps.exif_transpose(image).convert("RGB"))[:, :, ::-1]
    # The step that looks for upside-down text turns short amounts such as 0,99 into 660
    result = _engine()(pixels, use_cls=False)
    if result.boxes is None:
        return []
    return flatten(result.txts, np.array(result.boxes))


def flatten(texts: list[str], boxes: np.ndarray) -> list[Word]:
    """Undo the tilt and bend of the page.

    boxes holds the four corners of each text, clockwise from the top left. The slope of the
    longer texts shows how the page leans at each place: slope = a + b*x + c*y. Following that
    slope back to the left edge gives the height each text would have on a flat page.
    """
    left, right = boxes[:, [0, 3]].mean(axis=1), boxes[:, [1, 2]].mean(axis=1)
    x, y = boxes.mean(axis=1).T
    width = np.maximum(right[:, 0] - left[:, 0], 1)
    height = np.linalg.norm(boxes[:, 3] - boxes[:, 0], axis=1)
    slope = (right[:, 1] - left[:, 1]) / width

    terms = np.stack([np.ones_like(x), x, y], axis=1)
    used = width > 2 * height
    lean = np.zeros(3)
    for _ in range(2):  # the second time without the texts that lean differently
        if used.sum() < 10:
            break
        weight = np.sqrt(width[used])
        lean = np.linalg.lstsq(terms[used] * weight[:, None], slope[used] * weight, rcond=None)[0]
        error = np.abs(slope - terms @ lean)
        used &= error <= 3 * np.median(error[used])

    flat = y - np.stack([x, x**2 / 2, x * y], axis=1) @ lean
    return [
        Word(text, float(l[0]), float(m - h / 2), float(r[0]), float(m + h / 2))
        for text, l, r, m, h in zip(texts, left, right, flat, height, strict=True)
    ]
