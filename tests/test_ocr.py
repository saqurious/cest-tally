import numpy as np
from PIL import Image

from cest_tally.reading.ocr import flatten, read_image
from cest_tally.reading.pdf import render_pages
from cest_tally.reading.rows import rebuild_rows
from evaluation.generate import build
from tests.test_graph import SAMPLES


def test_flatten_puts_a_bent_row_back_together():
    texts, boxes = [], []
    for row in range(12):
        for text, x, width in ((f"item {row}", 100, 600), (f"price {row}", 1000, 80)):
            def height(at, row=row):  # leans more and more to the right
                return 100 + 40 * row + 0.02 * at + 0.00004 * at**2
            top_left, top_right = (x, height(x)), (x + width, height(x + width))
            corners = [top_left, top_right, (top_right[0], top_right[1] + 25), (x, top_left[1] + 25)]
            texts.append(text)
            boxes.append(corners)
    rows = rebuild_rows(flatten(texts, np.array(boxes)), 0.5)
    assert rows == [f"item {row}   price {row}" for row in range(12)]


def test_tilted_photo_keeps_every_price_with_its_product():
    page = render_pages((SAMPLES / "fr-09.pdf").read_bytes(), dpi=150)[0]
    photo = page.convert("RGB").rotate(-2, resample=Image.Resampling.BICUBIC, fillcolor="white")
    rows = rebuild_rows(read_image(photo), 0.5)
    expected, _ = build("fr", 9)
    for item in expected.line_items:
        row = next(r for r in rows if item.description.printed.split()[0] in r)
        assert item.line_total.printed in row


def test_blank_photo_has_no_text():
    assert read_image(Image.new("RGB", (400, 400), "white")) == []
