# C'est Tally: release notes

## 0.1.0, internal pilot (1 January 2027)

The first version reads one Dutch, French or English till receipt at a time, on your own computer.

**What it does**

- Reads PDFs, scans and photos, and straightens tilted or bent pages.
- Hides personal details before the text goes to the model.
- Extracts shop, date, products, discounts, VAT and totals, and runs seven checks.
- Lets you correct, confirm and download the result as JSON or CSV.
- Shows its own accuracy, including every mistake in the saved tests.
- Connects to any provider with an OpenAI-compatible address, from the app or a settings file.
- Starts with one command, with or without Docker.

**Accuracy on receipts kept apart for the final test**

| | PDFs (3) | Target | Scans and photos (4) | Target |
| --- | --- | --- | --- | --- |
| Header fields | 92% | 95% | 81% | 85% |
| Totals and VAT | 80% | 95% | 82% | 85% |
| Line items | 96% | 90% | 80% | 70% |

Overall, 140 of 159 values were right (88.1%). The total to pay and the shop name were right on all seven receipts.

**Why four targets were missed**

- The model filled in values that are not on the receipt: 11 of the 19 mistakes. In one case it took a discount for VAT and made up a subtotal to match, so the check passed.
- Seven receipts is a small set, so one mistake weighs several points.

**Known problems**

- A wrong or invented value can pass every check. This happened on three of the seven receipts.
- Photos with cut-off edges, shadows or folds give more mistakes.
- Hiding personal details uses fixed rules and can miss some, such as a name without a label.
- The repair agent is off by default, because it did not improve the final score.

**Next**

1. Fewer invented values.
2. A new test with more receipts, mostly Dutch and English.
3. Supplier invoices.

See the [user guide](05-cest-tally-user-guide.md) to get started.
