"""Create the synthetic till receipts: the answers first, then a PDF that prints them.

The same receipts come out on every run. Shops, addresses and products are invented.
"""
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from cest_tally.models.schema import Adjustment, Document, LineItem, Value, VatLine

OUT = Path("samples/synthetic")
CENT = Decimal("0.01")

# Low and high VAT rates, used in turn for the receipts of each language
RATES = {"nl": [("6", "21"), ("9", "21")], "fr": [("6", "21"), ("5.5", "20")], "en": [("0", "23")]}
MONTHS = {
    "nl": ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"],
    "fr": ["janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}
DAYS = {
    "nl": ["Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"],
    "fr": ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
SHOPS = {
    "nl": [("Kruidenier De Molen", "Voorbeeldstraat 12, 1000 Voorbeeldstad"),
           ("Buurtmarkt Linde", "Fictielaan 8, 2000 Voorbeelddorp")],
    "fr": [("Épicerie du Moulin", "Rue de l'Exemple 12, 1000 Exempleville"),
           ("Au Panier Vert", "Avenue Fictive 8, 75000 Exempleville")],
    "en": [("Greenfield Grocers", "12 Example Street, Sampletown"),
           ("The Corner Pantry", "8 Fiction Road, Sampleford")],
}
WORDS = {
    "nl": {"receipt": "Kassaticket", "item": "Omschrijving", "qty": "Aantal", "price": "Prijs",
               "amount": "Bedrag", "subtotal": "Subtotaal", "total": "TE BETALEN", "vat": "BTW", "net": "Netto",
               "sum": "Totaal", "discount": "Korting", "deposit": "Statiegeld", "rounding": "Afronding",
               "included": "Totale korting: {} (reeds verrekend)", "cash": "Contant", "card": "Bancontact",
               "thanks": "Bedankt en tot ziens!"},
    "fr": {"receipt": "Ticket", "item": "Désignation", "qty": "Quant.", "price": "Prix", "amount": "Montant",
               "subtotal": "Sous-total", "total": "A PAYER", "vat": "TVA", "net": "HT", "sum": "Total",
               "discount": "Remise", "deposit": "Consigne", "rounding": "Arrondi",
               "included": "Réduction totale : {} (déjà déduite)", "cash": "Espèces", "card": "Carte",
               "thanks": "Merci et à bientôt !"},
    "en": {"receipt": "Receipt", "item": "Item", "qty": "Qty", "price": "Price", "amount": "Amount",
               "subtotal": "Subtotal", "total": "TOTAL TO PAY", "vat": "VAT", "net": "Net", "sum": "Total",
               "discount": "Discount", "deposit": "Deposit", "rounding": "Rounding",
               "included": "Total savings: {} (already deducted)", "cash": "Cash", "card": "Card",
               "thanks": "Thank you, see you soon!"},
}
# Extra text around the receipt that must not end up in the result
CLUTTER = {
    "nl": {
        "header": ["Tel. 02 000 00 00 - www.voorbeeld.example", "Ma-Vr 08.00-20.00  Za 08.00-18.00",
                "U werd geholpen door Noor, kassa 3"],
        "advert": ["Proef deze week ons feestassortiment!", "Elke zaterdag van 14 tot 18 uur"],
        "loyalty": ["Klantenkaart: 62 punten gespaard", "Nieuw saldo: 1.240 punten"],
        "coupon": ["*** WAARDEBON ***", "2,00 EUR korting op uw volgende", "aankoop vanaf 25,00 EUR",
                "Geldig tot 31/01/2027"],
    },
    "fr": {
        "header": ["Tél. 02 000 00 00 - www.exemple.example", "Lu-Ve 08.00-20.00  Sa 08.00-18.00",
                "Votre caissière : Noor, caisse 3"],
        "advert": ["Venez goûter notre assortiment de fête !", "Chaque samedi de 14 h à 18 h"],
        "loyalty": ["Carte client : 62 points gagnés", "Nouveau solde : 1.240 points"],
        "coupon": ["*** BON D'ACHAT ***", "2,00 EUR de remise sur votre prochain", "achat dès 25,00 EUR",
                "Valable jusqu'au 31/01/2027"],
    },
    "en": {
        "header": ["Tel. 01 000 0000 - www.sample.example", "Mon-Fri 08.00-20.00  Sat 08.00-18.00",
                "You were served by Noor, till 3"],
        "advert": ["Come and taste our festive range!", "Every Saturday from 14.00 to 18.00"],
        "loyalty": ["Loyalty card: 62 points earned", "New balance: 1,240 points"],
        "coupon": ["*** VOUCHER ***", "2.00 EUR off your next purchase", "of 25.00 EUR or more",
                "Valid until 31/01/2027"],
    },
}
# Convenience store wording: category names and the card payment slip
EXPRESS = {
    "nl": {"food": "VOEDING", "other": "NON-FOOD", "slip": "KLANTENTICKET", "amount": "BEDRAG",
           "approved": "BETALING GOEDGEKEURD", "count": "Artikelen"},
    "fr": {"food": "ALIMENTAIRE", "other": "NON ALIMENTAIRE", "slip": "TICKET CLIENT",
           "amount": "MONTANT", "approved": "PAIEMENT ACCEPTE", "count": "Articles"},
    "en": {"food": "GROCERY", "other": "HOUSEHOLD", "slip": "CUSTOMER COPY", "amount": "AMOUNT",
           "approved": "PAYMENT APPROVED", "count": "Items"},
}
# Standard example numbers, not real accounts
IBANS = {"nl": "BE68 5390 0754 7034", "fr": "BE68 5390 0754 7034", "en": "IE29 AIBK 9311 5212 3456 78"}
# Name, price, and whether the high VAT rate applies
PRODUCTS = {
    "nl": [("Halfvolle melk 1L", "1.29", 0), ("Volkorenbrood", "2.75", 0), ("Eieren 12 st", "3.89", 0),
           ("Jonge kaas 400g", "5.49", 0), ("Pindakaas 350g", "2.99", 0), ("Yoghurt naturel 1kg", "1.85", 0),
           ("Spaghetti 500g", "1.19", 0), ("Tomatenblokjes 400g", "0.79", 0), ("Koffie gemalen 250g", "4.65", 0),
           ("Olijfolie 500ml", "7.95", 0), ("Afwasmiddel 500ml", "1.99", 1), ("Keukenrol 4 st", "3.49", 1),
           ("Tandpasta 75ml", "2.45", 1)],
    "fr": [("Lait demi-écrémé 1L", "1.29", 0), ("Pain complet", "2.60", 0), ("Oeufs plein air x12", "3.95", 0),
           ("Fromage râpé 200g", "2.89", 0), ("Confiture fraise 370g", "3.15", 0), ("Yaourt nature x4", "1.75", 0),
           ("Pâtes penne 500g", "1.09", 0), ("Haricots verts 400g", "1.35", 0), ("Café moulu 250g", "4.79", 0),
           ("Huile d'olive 50cl", "7.90", 0), ("Liquide vaisselle", "2.05", 1), ("Essuie-tout x4", "3.59", 1),
           ("Dentifrice 75ml", "2.39", 1)],
    "en": [("Semi-skimmed milk 1L", "1.25", 0), ("Wholemeal bread", "2.35", 0), ("Free range eggs 12", "3.79", 0),
           ("Mature cheddar 350g", "4.85", 0), ("Peanut butter 340g", "2.95", 0), ("Natural yoghurt 500g", "1.65", 0),
           ("Penne pasta 500g", "1.15", 0), ("Chopped tomatoes 400g", "0.85", 0), ("Ground coffee 227g", "4.49", 0),
           ("Olive oil 500ml", "7.75", 0), ("Washing-up liquid", "1.89", 1), ("Kitchen roll 4pk", "3.65", 1),
           ("Toothpaste 75ml", "2.55", 1)],
}
WEIGHED = {
    "nl": [("Bananen", "1.99"), ("Tomaten", "2.89"), ("Appels Jonagold", "2.35")],
    "fr": [("Bananes", "1.99"), ("Courgettes", "1.88"), ("Pommes Gala", "2.49")],
    "en": [("Bananas loose", "1.75"), ("Carrots loose", "1.29"), ("Gala apples", "2.65")],
}
# What each of a language's ten receipts looks like and tests
VARIANTS = [
    {"layout": "leading", "weighed": 1},
    {"layout": "express", "weighed": 2},
    {"layout": "under", "discount": True, "weighed": 1, "clutter": True},
    {"layout": "columns", "deposit": True},
    {"layout": "table", "weighed": 3, "items": 14, "clutter": True},
    {"layout": "under", "rounding": True, "deposit": True},
    {"layout": "columns", "no_vat": True, "clutter": True},
    {"layout": "under", "no_date": True, "no_number": True},
    {"layout": "table", "already_deducted": True, "no_vat": True, "weighed": 3, "items": 12, "three_decimals": True,
         "clutter": True},
    {"layout": "columns", "till_subtotal": True, "discount": True, "three_decimals": True, "weighed": 1},
]


def money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, ROUND_HALF_UP)


def shorten(name: str) -> str:
    """'Halfvolle melk 1L' -> 'HALF.MELK 1L', as small tills print it."""
    first, *rest = name.upper().split()
    return f"{first[:4]}.{' '.join(rest)}" if rest else first


def build(language: str, number: int) -> tuple[Document, dict]:
    """Return the correct answers, and what the page needs besides them."""
    rng = random.Random(f"{language}-{number}")
    options = VARIANTS[number - 1]
    words = WORDS[language]
    mark = "." if language == "en" else ","

    def show(value: Decimal) -> str:
        return str(value).replace(".", mark)

    def printed(value: Decimal | str) -> Value:
        return Value(printed=value if isinstance(value, str) else show(value))

    low, high = RATES[language][number % len(RATES[language])]
    gross = {low: Decimal(0), high: Decimal(0)}
    letters = {low: "A", high: "B", "0": "A" if low == "0" else "C"}
    items, item_letters = [], []

    def add(name: str, quantity: str, price: Decimal, rate: str) -> None:
        total = money(Decimal(quantity.split()[0]) * price)
        gross[rate] += total
        # A till roll prints no quantity or price for a single item
        no_quantity = options["layout"] == "under" and quantity == "1"
        no_price = no_quantity or (options["layout"] == "leading" and "kg" not in quantity)
        if options["layout"] == "express":
            name = shorten(name)
        items.append(LineItem(
            description=printed(name),
            quantity=Value() if no_quantity else printed(quantity.replace(".", mark)),
            unit_price=Value() if no_price else printed(price),
            line_total=printed(total),
        ))
        item_letters.append(letters[rate])

    chosen = rng.sample(PRODUCTS[language][:10], min(options.get("items", rng.randint(4, 7)) - 3, 10))
    chosen += rng.sample(PRODUCTS[language][10:], rng.randint(1, 2))
    for name, price, is_high in chosen:
        value = Decimal(price)
        if options.get("three_decimals") and rng.random() < 0.4:
            value += Decimal("0.001") * rng.randint(1, 9)
        add(name, str(rng.choice([1, 1, 1, 2, 2, 3, 6])), value, high if is_high else low)
    for name, price in rng.sample(WEIGHED[language], options.get("weighed", 0)):
        add(name, f"{Decimal(rng.randint(180, 1450)) / 1000:.3f} kg", Decimal(price), low)

    items_total = sum(gross.values())
    if options["layout"] == "express":  # food first, then the rest
        items = [item for _, item in sorted(zip(item_letters, items), key=lambda pair: pair[0])]
        item_letters.sort()

    adjustments = []
    if options.get("discount"):
        amount = Decimal(rng.choice(["0.50", "1.00", "1.25"]))
        name = f"{words['discount']} {chosen[0][0]}"
        adjustments.append(Adjustment(description=printed(name), amount=printed(-amount)))
        gross[low] -= amount
    if options.get("deposit"):
        amount = Decimal(rng.choice(["0.10", "0.30", "0.60"]))
        adjustments.append(Adjustment(description=printed(words["deposit"]), amount=printed(amount)))
        gross["0"] = gross.get("0", Decimal(0)) + amount
    before_rounding = total = sum(gross.values())
    if options.get("rounding"):
        total = (total / Decimal("0.05")).quantize(Decimal(1), ROUND_HALF_UP) * Decimal("0.05")
        if total != before_rounding:
            adjustments.append(Adjustment(
                description=printed(words["rounding"]), amount=printed(total - before_rounding)
            ))

    vat_lines, vat_letters = [], []
    net_sum = vat_sum = Decimal(0)
    for rate, amount in gross.items():
        if options.get("no_vat") or not amount:
            continue
        net = money(amount / (1 + Decimal(rate) / 100))
        net_sum, vat_sum = net_sum + net, vat_sum + amount - net
        vat_lines.append(VatLine(
            rate=printed(f"{show(Decimal(rate))}%"), taxable_amount=printed(net),
            vat_amount=printed(money(amount - net)),
        ))
        vat_letters.append(letters[rate])

    vat_totals = vat_lines and options["layout"] != "express"

    day = date(2026, 1, 5) + timedelta(days=rng.randint(0, 340))
    printed_date = rng.choice([
        f"{day:%d/%m/%Y} {rng.randint(8, 20):02}:{rng.randint(0, 59):02}",
        f"{day:%d-%m-%y}",
        f"{DAYS[language][day.weekday()]} {day:%d/%m/%Y}",
        f"{day.day} {MONTHS[language][day.month - 1]} {day.year}",
    ])
    shop, address = SHOPS[language][number % 2]
    doc = Document(
        document_type="receipt",
        language=language,
        seller=printed(shop),
        document_date=Value() if options.get("no_date") else printed(printed_date),
        document_number=Value() if options.get("no_number") else printed(f"{rng.randint(1, 99999):06}"),
        currency=printed("EUR"),
        line_items=items,
        adjustments=adjustments,
        vat_lines=vat_lines,
        subtotal=printed(net_sum) if vat_totals else Value(),
        total_vat=printed(money(vat_sum)) if vat_totals else Value(),
        total=printed(money(total)),
        iban=printed(IBANS[language]) if options.get("clutter") else Value(),
    )
    page = {
        "layout": options["layout"], "words": words, "address": address, "day": day,
        "item_letters": item_letters, "vat_letters": vat_letters,
        "payment": words["cash" if options.get("rounding") else "card"],
        "till_subtotal": show(items_total) if options.get("till_subtotal") else None,
        "note": words["included"].format("€ " + show(Decimal(rng.choice(["1.98", "2.40"]))))
        if options.get("already_deducted") else None,
        "clutter": CLUTTER[language] if options.get("clutter") else None,
    }
    return doc, page


def write_roll(path: Path, lines: list[tuple[str, bool]]) -> None:
    height = len(lines) * 11 + 40
    pdf = canvas.Canvas(str(path), pagesize=(226, height), invariant=1)
    for row, (text, bold) in enumerate(lines):
        pdf.setFont("Courier-Bold" if bold else "Courier", 8)
        pdf.drawString(12, height - 26 - row * 11, text)
    pdf.save()


def draw_express(path: Path, doc: Document, page: dict) -> None:
    """A convenience store roll: categories, weights on their own line, and a card slip."""
    words, express, width = page["words"], EXPRESS[doc.language], 42
    total = doc.total.printed
    lines = [
        (doc.seller.printed.center(width), True),
        (page["address"].center(width), False),
        (f"{words['receipt']} {doc.document_number.printed}", False),
        (doc.document_date.printed, False),
        (f"{words['item']:<21}{words['qty']:>7}{words['price']:>6}{words['amount']:>8}", False),
        ("-" * width, False),
    ]
    for letter, category in (("A", express["food"]), ("B", express["other"])):
        group = [i for i, own in zip(doc.line_items, page["item_letters"], strict=True) if own == letter]
        lines.append((f"*** {category} ***", False))
        for item in group:
            weight = item.quantity.printed if item.quantity.printed.endswith("kg") else None
            quantity = "1" if weight else item.quantity.printed
            lines.append(((f" {item.description.printed:<20}{quantity:>7}"
                          f"{item.unit_price.printed:>6}{item.line_total.printed:>8}"), False))
            if weight:
                lines.append((f"     {weight}", False))
        amount = sum(Decimal(i.line_total.printed.replace(",", ".")) for i in group)
        label = f"*** S/{words['sum']} {category} ***"
        shown = str(amount) if doc.language == "en" else str(amount).replace(".", ",")
        lines.append((label + shown.rjust(width - len(label)), False))
    lines += [
        ("-" * width, False),
        (f" {words['sum']}" + total.rjust(width - 1 - len(words["sum"])), True),
        (f" {len(doc.line_items)} {express['count']}", False),
        *((f"({v.rate.printed} x {v.taxable_amount.printed} = {v.vat_amount.printed} )", False)
          for v in doc.vat_lines),
        (f" {words['card']}" + total.rjust(width - 1 - len(words["card"])), False),
        ("-" * width, False),
        *((text, False) for text in (
            express["slip"], "000000000000001", "A0000000000000", "XXXXXXXXXXXX0000 01",
            f"{page['day']:%d/%m/%Y}", f"{express['amount']} {total} EUR",
            "00/0000000000/00 000001", express["approved"],
        )),
    ]
    write_roll(path, lines)


def draw_roll(path: Path, doc: Document, page: dict) -> None:
    """A narrow till roll: prices below the items, in columns, or the quantity before the name."""
    words, width = page["words"], 42
    columns = page["layout"] == "columns"
    lines: list[tuple[str, bool]] = []

    def put(text: str = "", bold: bool = False) -> None:
        lines.append((text, bold))

    def pair(left: str, right: str, bold: bool = False) -> None:
        put(left + right.rjust(width - len(left)), bold)

    put(doc.seller.printed.center(width), True)
    put(page["address"].center(width))
    clutter = page["clutter"]
    if clutter:
        for text in [*clutter["header"], f"IBAN {doc.iban.printed}", "", *clutter["advert"]]:
            put(text.center(width))
    put()
    if doc.document_number.printed:
        put(f"{words['receipt']} {doc.document_number.printed}")
    if doc.document_date.printed:
        put(doc.document_date.printed)
    put("-" * width)
    if columns:
        put(f"{words['item']:<21}{words['qty']:>7}{words['price']:>6}{words['amount']:>8}")
    for item, letter in zip(doc.line_items, page["item_letters"]):
        if columns:
            quantity = item.quantity.printed.replace(" kg", "kg")
            put(f"{item.description.printed:<21}{quantity:>7}{item.unit_price.printed:>6}"
                f"{item.line_total.printed:>8}")
        elif page["layout"] == "leading":
            if item.unit_price.printed:
                put(f"   {item.description.printed}")
                pair(f"   {item.quantity.printed} x {item.unit_price.printed}", item.line_total.printed)
            else:
                pair(f"{item.quantity.printed:>2} {item.description.printed}", item.line_total.printed)
        else:
            pair(item.description.printed, f"{item.line_total.printed} {letter}")
            if item.quantity.printed:
                put(f"   {item.quantity.printed} x {item.unit_price.printed}")
    if page["till_subtotal"]:
        pair(words["subtotal"], page["till_subtotal"])
    for adjustment in doc.adjustments:
        pair(adjustment.description.printed, adjustment.amount.printed + ("" if columns else "  "))
    put("-" * width)
    pair(f"{words['total']} EUR", doc.total.printed, True)
    pair(page["payment"], doc.total.printed)
    if doc.vat_lines:
        put()
        put(f"{words['vat']:<10}{words['net']:>16}{words['vat']:>16}")
        for vat, letter in zip(doc.vat_lines, page["vat_letters"]):
            put(f"{letter + ' ' + vat.rate.printed:<10}{vat.taxable_amount.printed:>16}{vat.vat_amount.printed:>16}")
        put(f"{words['sum']:<10}{doc.subtotal.printed:>16}{doc.total_vat.printed:>16}")
    put()
    if clutter:
        for text in [*clutter["loyalty"], ""]:
            put(text.center(width))
    put(words["thanks"].center(width))
    if clutter:
        for text in ["", *clutter["coupon"]]:
            put(text.center(width))

    write_roll(path, lines)


def draw_table(path: Path, doc: Document, page: dict) -> None:
    """A full-page receipt with a ruled table, as some supermarkets send by email."""
    words = page["words"]
    _width, height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    edges = [40, 62, 330, 400, 470, 555]

    def cells(y: float, texts: list[str], font: str = "Helvetica") -> None:
        pdf.setFont(font, 9)
        for i, text in enumerate(texts):
            if i < 2:
                pdf.drawString(edges[i] + 5, y, text)
            else:
                pdf.drawRightString(edges[i + 1] - 6, y, text)

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(40, height - 60, doc.seller.printed)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(40, height - 76, page["address"])
    pdf.drawRightString(555, height - 60, f"{words['receipt']} {doc.document_number.printed}")
    pdf.drawRightString(555, height - 76, doc.document_date.printed)

    top = height - 105
    clutter = page["clutter"]
    if clutter:
        for i, text in enumerate([*clutter["header"], f"IBAN {doc.iban.printed}"]):
            pdf.drawString(40, height - 88 - i * 12, text)
        pdf.roundRect(310, height - 132, 245, 42, 10)
        for i, text in enumerate(clutter["advert"]):
            pdf.drawCentredString(432, height - 107 - i * 14, text)
        top -= 45
    cells(top - 14, ["", words["item"], words["qty"], words["price"], words["amount"]], "Helvetica-Bold")
    pdf.line(40, top - 20, 555, top - 20)
    y = top - 36
    for item, letter in zip(doc.line_items, page["item_letters"]):
        cells(y, [letter, item.description.printed, item.quantity.printed,
                  item.unit_price.printed, item.line_total.printed])
        y -= 16
    if page["note"]:
        cells(y - 6, ["", page["note"]])
        y -= 22
    pdf.rect(40, y, 515, top - y)
    for x in edges[1:-1]:
        pdf.line(x, y, x, top)

    y -= 34
    pdf.rect(330, y - 8, 225, 26)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(338, y, words["total"])
    pdf.drawRightString(547, y, f"€ {doc.total.printed}")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(338, y - 24, page["payment"])
    pdf.drawRightString(547, y - 24, f"€ {doc.total.printed}")
    if doc.vat_lines:
        rows = [("", words["vat"], words["net"], words["vat"])]
        rows += [(letter, v.rate.printed, v.taxable_amount.printed, v.vat_amount.printed)
                 for v, letter in zip(doc.vat_lines, page["vat_letters"])]
        rows.append(("", words["sum"], doc.subtotal.printed, doc.total_vat.printed))
        for i, (letter, rate, net, vat) in enumerate(rows):
            pdf.drawString(45, y - i * 14, letter)
            pdf.drawString(62, y - i * 14, rate)
            pdf.drawRightString(180, y - i * 14, net)
            pdf.drawRightString(250, y - i * 14, vat)
    if clutter:
        for i, text in enumerate(clutter["loyalty"]):
            pdf.drawString(338, y - 52 - i * 12, text)
        pdf.setDash(3, 3)
        pdf.rect(40, y - 165, 515, 70)
        for i, text in enumerate(clutter["coupon"]):
            pdf.drawCentredString(297, y - 111 - i * 14, text)
    pdf.save()


DRAW = {"table": draw_table, "express": draw_express}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for language in PRODUCTS:
        for number in range(1, len(VARIANTS) + 1):
            doc, page = build(language, number)
            path = OUT / f"{language}-{number:02}.pdf"
            DRAW.get(page["layout"], draw_roll)(path, doc, page)
            path.with_suffix(".expected.json").write_text(
                doc.model_dump_json(indent=2, exclude_defaults=True) + "\n", "utf-8", newline="\n"
            )
    print(f"{len(PRODUCTS) * len(VARIANTS)} receipts written to {OUT}")


if __name__ == "__main__":
    main()
