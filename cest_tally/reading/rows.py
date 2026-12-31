"""Put words back into printed rows, so each price stays with its item."""
import itertools
from dataclasses import dataclass

COLUMN_GAP = 1.0  # a gap wider than this many line heights starts a new column


@dataclass
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def middle(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return self.y1 - self.y0


def rebuild_rows(words: list[Word], row_group_factor: float) -> list[str]:
    """Words whose centres are within row_group_factor line heights share a row."""
    rows: list[list[Word]] = []
    for word in sorted(words, key=lambda w: w.middle):
        if rows and word.middle - rows[-1][0].middle <= row_group_factor * rows[-1][0].height:
            rows[-1].append(word)
        else:
            rows.append([word])
    return [_join(sorted(row, key=lambda w: w.x0)) for row in rows]


def _join(row: list[Word]) -> str:
    text = row[0].text
    for left, right in itertools.pairwise(row):
        text += "   " if right.x0 - left.x1 > COLUMN_GAP * left.height else " "
        text += right.text
    return text
