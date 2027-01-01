"""OCR for scans and photos: PaddleOCR's models, run by RapidOCR."""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageOps
from rapidocr import RapidOCR

from cest_tally.reading.rows import Word, group_rows, join_row


@lru_cache(maxsize=1)
def _engine() -> RapidOCR:
    # Photos are shrunk to max_side_len. The standard 2000 loses small digits on a full page
    return RapidOCR(params={"Global.log_level": "error", "Global.max_side_len": 4000})


def reread_row(image: Image.Image, row: list[Word], row_group_factor: float) -> tuple[list[str], int]:
    """Read one row again from an enlarged strip that follows the curve of the row.

    Returns the rows in the strip, and which of them is the row itself.
    """
    pixels = np.array(ImageOps.exif_transpose(image).convert("RGB"))
    x, y, heights = zip(*sorted(word.photo for word in row), strict=True)
    height = float(np.median(heights))
    half = round(2.2 * height)  # enough for the rows just above and below
    columns = np.arange(pixels.shape[1])
    middle = np.interp(columns, x, y).round().astype(int)
    lines = np.clip(middle + np.arange(-half, half)[:, None], 0, pixels.shape[0] - 1)
    strip = Image.fromarray(pixels[lines, columns])
    strip = strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.LANCZOS)
    words = read_image(strip)
    # Letters stacked in a column, such as VAT codes, are sometimes read as one tall text
    typical = np.median([word.height for word in words]) if words else 0
    rows = group_rows([w for w in words if w.height < 1.8 * typical], row_group_factor)
    if not rows:
        return [], 0
    distance = [abs(np.mean([word.middle for word in found]) - 2 * half) for found in rows]
    return [join_row(found) for found in rows], int(np.argmin(distance))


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
        Word(text, float(l[0]), float(m - h / 2), float(r[0]), float(m + h / 2),
             photo=(float(a), float(b), float(h)))
        for text, l, r, m, a, b, h in zip(texts, left, right, flat, x, y, height, strict=True)
    ]
