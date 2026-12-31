from cest_tally.reading.rows import Word, rebuild_rows


def word(text, x, y, width=20):
    return Word(text, x, y, x + width, y + 10)


def test_slightly_tilted_row_stays_together():
    words = [word("1,29", 200, 3), word("MELK", 0, 0), word("1L", 25, 1)]
    assert rebuild_rows(words, 0.5) == ["MELK 1L   1,29"]


def test_two_rows_stay_apart():
    words = [word("MELK", 0, 0), word("1,29", 200, 0), word("KAAS", 0, 12), word("5,49", 200, 12)]
    assert rebuild_rows(words, 0.5) == ["MELK   1,29", "KAAS   5,49"]
