"""Hides personal details in the text before it goes to the model. Runs on this computer only.

Fixed rules reduce personal data. They cannot promise to find all of it.
"""
import re

GAP = " " * 3  # between columns, see join_row

# The app needs these, so the real value is put back into the model's reply
NEEDED = {
    # At least 15 characters, because a VAT number starts in the same way
    "IBAN": re.compile(r"\b(?=(?:[A-Z0-9] ?){15})[A-Z]{2}\d{2} ?[A-Z0-9]{4}(?: ?\d{4}){1,6}(?: ?\d{1,3})?(?!\w)"),
    "REFERENCE": re.compile(r"(?:\+{3}|\*{3})\d{3}/\d{4}/\d{5}(?:\+{3}|\*{3})"),
}

CARD_LABEL = (
    r"(?:klanten|bonus|bank|leden|spaar)?kaart|carte|(?:loyalty )?card|visa|mastercard|maestro"
    r"|bancontact|xtra|klantn(?:umme)?r|lidn(?:umme)?r|member(?:ship)?|client|customer|klant"
)
NUMBER_SIGN = r"(?: ?(?:nummer|numéro|number|nr|no|n°|id)\b\.?)?"
STAFF_LABEL = (
    r"(?:kassi[eè]re?|kassamedewerk(?:st)?er|caiss[il]ère?|caiss[il]er|cashier|vendeu(?:r|se)"
    r"|verkoper|served by|(?:geholpen|bediend) door|servi(?:e)? par)"
)
PERSON_LABEL = r"(?:klant|client|cliente|customer|naam|nom|name)"
NAME = r"(?-i:[A-ZÀ-Ý][\w'’-]*(?: [A-ZÀ-Ý][\w'’-]*){0,2})"

# In this order. The first group, if there is one, stays.
HIDE = [
    ("EMAIL", r"[\w.+-]+ ?@ ?[\w-]+(?:\.[\w-]+)+"),
    ("CARD", r"(?:[*•#xX]{2,}[ -]?){2,}\d{2,4}\b|[*•xX]{4,}[ -]?\d{2,4}\b"),
    ("CARD", rf"(\b(?:{CARD_LABEL}){NUMBER_SIGN}[ :.#-]*)\d(?:[ -]?[\d*xX]){{3,}}(?![\d.,]*[.,]\d)"),
    ("PHONE", (r"(\b(?:t[eé]l(?:[eé]phone|efoon)?|gsm|phone|mobile|whatsapp|fax)\b[^\d+(]{0,15})"
              r"[+(]?\d(?:[ ./()-]{0,2}\d){5,}")),
    ("PHONE", r"(?<!\d)(?:\+|00)\d{2}(?:[ ./()-]{0,2}\d){7,10}(?!\d)"),
    ("NAME", rf"(\b{STAFF_LABEL}\b[ :]*){NAME}"),
    ("NAME", rf"(\b{PERSON_LABEL} ?: ?){NAME}"),
]
HIDE = [(kind, re.compile(pattern, re.IGNORECASE)) for kind, pattern in HIDE]

STREET = re.compile(
    r"\b[\w'-]*(?:straat|laan|steenweg|weg|plein|dreef|baan|kaai) \d+\w?\b"
    r"|\b(?:\d+\w?,? )?(?:rue|avenue|av\.|chaussée|ch\.|boulevard|bd\.?|place|quai|allée)"
    r" (?-i:[\w'’.-]+ ){0,3}[\w'’.-]+(?: \d+\w?)\b"
    r"|\b\d+\w?,? (?:rue|avenue|chaussée|boulevard|place|quai|allée) [\w'’.-]+(?: [\w'’.-]+){0,3}"
    r"|\b\d+\w? (?:[\w'’-]+ ){1,3}(?:street|road|avenue|lane|square)\b",
    re.IGNORECASE,
)
TOWN = re.compile(r"\b\d{3,5}(?: [A-Z]{2})? [A-ZÀ-Ý][\w'’-]+(?:[ -][A-ZÀ-Ý][\w'’-]+){0,2}")

DAY, MONTH = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])"
# Long numbers are hidden, unless they belong to one of these
KEEP = re.compile(
    rf"(?<![\d.,/-]){DAY}[-/.]{MONTH}[-/.](?:(?:19|20)\d{{2}}(?=\d{{2}}:|[^\d/-]|$)|\d{{2}}(?![\d/-]|\.\d))"  # date
    rf"|(?<![\d.,/-])(?<!\d ){DAY} {MONTH} (?:19|20)\d{{2}}(?! ?\d{{2}}\b(?!:)|\d)"  # date with spaces
    r"|(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)"  # time
    r"|(?<![\d.,])\d+[.,]\d{1,3}(?!\d|[.,]\d)"  # amount or weight
    r"|\b(?:kassa)?(?:ticket|bon|receipt)(?:nummer| ?(?:nr|no|n°|number|numéro)\b\.?)?[ :#.]*\d[\d/-]*",
    re.IGNORECASE,
)
LONG_NUMBER = re.compile(r"(?<![\d.,])\d+(?:(?: ?[-/.] ?| )\d+)*")
LONG_NUMBER_DIGITS = 8


def hide_details(rows: list[str]) -> tuple[list[str], int, dict[str, str]]:
    """The same rows without personal details, how many were hidden, and the values to put back."""
    needed: dict[str, str] = {}
    hidden = 0
    result = []
    after_street = after_label = False
    for row in rows:
        for kind, pattern in NEEDED.items():
            for value in pattern.findall(row):
                mark = next((m for m, v in needed.items() if v == value), f"[{kind}{len(needed) + 1}]")
                needed[mark] = value
                row = row.replace(value, mark)

        if after_label:  # the name stands under its label
            row, found = re.subn(rf"(^|{GAP}){NAME}$", r"\1[NAME]", row)
            hidden += found
        for kind, pattern in HIDE:
            row, found = pattern.subn(lambda m, k=kind: f"{m[1] or '' if m.re.groups else ''}[{k}]", row)
            hidden += found
        after_label = bool(re.search(rf"\b{STAFF_LABEL}[ :]*$", row, re.IGNORECASE))

        row, streets = STREET.subn("[ADDRESS]", row)
        if streets or after_street:  # elsewhere '1234 MERK' is an article number and a brand
            row = TOWN.sub("[ADDRESS]", row, count=1)
        hidden += streets
        after_street = bool(streets)

        row, found = _hide_long_numbers(row)
        hidden += found
        result.append(row)
    return result, hidden, needed


def _hide_long_numbers(row: str) -> tuple[str, int]:
    parts, found, start = [], 0, 0
    for keep in [*KEEP.finditer(row), None]:
        end = keep.start() if keep else len(row)
        pieces = LONG_NUMBER.split(row[start:end])
        numbers = LONG_NUMBER.findall(row[start:end])
        for piece, number in zip(pieces, [*numbers, ""], strict=True):
            is_long = sum(c.isdigit() for c in number) >= LONG_NUMBER_DIGITS
            found += is_long
            parts += [piece, "[NUMBER]" if is_long else number]
        if keep:
            parts.append(keep[0])
            start = keep.end()
    return "".join(parts), found


def put_back(text: str | None, needed: dict[str, str]) -> str | None:
    """The real value for a mark such as [IBAN1]. Any other mark is no value at all."""
    for mark, value in needed.items():
        text = text and text.replace(mark, value)
    return None if text and re.fullmatch(r"\[[A-Z]+\d*\]", text) else text
