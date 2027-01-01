# C'est Tally: design decisions

Last updated: 1 January 2027

Related documents:
- [01-cest-tally-business-requirements](01-cest-tally-business-requirements.md)
- [02-cest-tally-functional-requirements](02-cest-tally-functional-requirements.md)
- [03-cest-tally-technical-design](03-cest-tally-technical-design.md)

**Decided** means Saquib chose or confirmed it. **Proposed** means it still needs his confirmation or depends on an open question.

## Decided

### Product and scope

| ID | Decision | Reason |
|---|---|---|
| D-01 | The product is called C'est Tally. | Name on the UI mockup and code. |
| D-02 | The documents treat it as a real product. | Requirements stay focused on what users need. |
| D-03 | The pilot reads till receipts only, as text-based PDFs, scans and photos. Invoices follow in a later version. | Matches the real grocery documents and saves time. The pilot skips the invoice-only checks V-3 and V-7. |
| D-04 | It supports Dutch, French and English. | French was added after the first draft. |
| D-05 | It extracts header fields, line items, VAT, totals and payment details. | Chosen in the first planning round. |
| D-06 | There is no public demo. The pilot runs locally. | Avoids hosting limits, open API costs and most privacy risk. |
| D-07 | Version 1 is an internal pilot. Customer launch is a later milestone. | Launch needs privacy and contract conditions that take longer. |

### Technology

| ID | Decision | Reason |
|---|---|---|
| D-08 | Python. | Main language for the project. |
| D-09 | OCR followed by a language model. | Chosen over a model-only or local-only approach. |
| D-10 | Streamlit interface, based on the existing UI code. | A small web UI was wanted, and the layout is already written. |
| D-11 | Packaged with Docker. | Makes set-up simple. |
| D-12 | LangGraph runs the workflow, with an agent for repairs. | The normal path is fixed. Only repairs need a choice of action. |

### Pilot features

| ID | Decision | Reason |
|---|---|---|
| D-13 | The repair agent is a "Must" for the pilot. | Replaces the earlier single retry with a stronger model. |
| D-14 | The pilot has two pages. | Two finished pages are better than five with placeholders. |

### Test data

| ID | Decision | Reason |
|---|---|---|
| D-15 | Tests use real grocery documents and synthetic ones. | Real ones add credibility. Synthetic ones add volume and known answers. |

### Pilot plan and design

| ID | Decision | Reason |
|---|---|---|
| D-16 | The pilot is due on 3 January 2027, after four days of eight hours. | The plan has no spare time. |
| D-17 | The two pages are Verify & Audit and Accuracy report. | The second page proves that the app works. |
| D-18 | RapidOCR reads scans and photos, using PaddleOCR's models. There is no second engine. | It is much smaller than PaddleOCR's own software and has the models built in. On four real photos, 84 of 87 products ended up in the right row with the right prices. |
| D-19 | The agent has two actions: re-read part of the image, or ask again for one field. | Keeps the agent small enough for the pilot. |
| D-20 | The agent stops after three attempts. | Limits cost and delay. |
| D-21 | Fixed code decides whether a result passes, never the agent. | Stops the agent approving its own work. |
| D-22 | Repaired values must be traceable to the document. | Stops the agent inventing values to make totals match. |
| D-23 | "Verified" appears only after all checks pass and the user confirms. | OCR confidence does not prove the data is right. |
| D-24 | Users can correct values, which reruns the checks. | The UI code already has editable fields. |
| D-25 | Documents and results are kept in memory only, unless exported. | Protects personal data. |
| D-26 | Real documents are redacted and stay out of the code repository. | Protects personal data. |
| D-27 | Real and synthetic scores are reported separately. | Synthetic documents are usually easier. |
| D-28 | One application, one shared workflow and one Docker container. | Tests then measure exactly what users get. |
| D-29 | The model copies amounts as printed, and code converts them. | Conversion can be tested, and errors are easier to trace. |
| D-30 | The document's row layout is kept after OCR. | Keeps each price with the right item. |

### Workflow and naming

| ID | Decision | Reason |
|---|---|---|
| D-31 | The workflow has eight steps: intake, read, protect, extract, normalise, validate, repair and finalise. | Each step has one job and can be tested alone. |
| D-32 | The model picks a repair action from the two allowed and names the field. Code carries it out. | The agent makes the choice, but cannot do anything outside its two actions. |
| D-33 | If a repair fixes one check but breaks another, the version with the fewest failed checks is kept. | A repair cannot leave a result with more failed checks than before. |
| D-34 | The agent does not run when the text is unreadable or the file is not a till receipt. | Repairs cannot help, so the document is flagged straight away. |
| D-35 | User corrections rerun only normalise, validate and finalise. | The agent cannot overwrite a user's change. |
| D-36 | Files are named `##-cest-tally-<document name>`. | Same convention as the Ask-a-Lotl documents. |

### Build

| ID | Decision | Reason |
|---|---|---|
| D-37 | The API address, key and model name are set in `.env`. | They can be changed later without a code change. |
| D-38 | Claude writes the code and Saquib reviews it. | Chosen on 30 December. |
| D-39 | Repairs may cost up to three times the first extraction of a document. | Limits cost on documents that cannot be repaired. |
| D-40 | uv manages the Python packages. | Chosen in place of pip. |
| D-41 | The subtotal field excludes VAT. A till subtotal that includes VAT is left out. | Otherwise check V-5 would add VAT twice and flag correct receipts. |
| D-42 | The pilot exports the full result as JSON and the line items as CSV. | CSV opens in a spreadsheet, and the UI code already exports line items this way. |
| D-43 | The interface uses the ivory, taupe and forest green theme, the shield logo, and Source Serif 4 for the product name. | Chosen for now. The font file is stored in the repo, so it works offline and contacts no outside service. |
| D-44 | The 30 synthetic receipts use five layouts, including one with the quantity before the name, and 12 of them carry clutter such as adverts, loyalty points and vouchers. | Real receipts contain text that must not end up in the result. |
| D-45 | Some real Colruyt receipts are tested as a pair: the PDF and a scan of the same purchase. | The PDF gives the correct answers, and the difference in score shows what OCR costs. |
| D-46 | Each test run saves its own report, named after the date and time it started. A stopped run continues in the same report. | Keeps a history without testing receipts twice. |
| D-47 | A receipt number counts only if it has a label. Discounts of zero are dropped, and a quantity with decimals but no unit is flagged unless the amounts prove it right. | These were the mistakes in the first test on real receipts. |
| D-48 | gpt-4.1-mini is the default model for the pilot. | First chosen because it answers without thinking first. Confirmed on 1 January by the comparison in D-54. |
| D-49 | Work is tracked as GitHub issues on a project board. Issue titles and commit messages have the form `type: verb ...`, with the type feat, fix, test, docs or build. | An issue and its commit read the same. This document keeps the reasons, the issues keep the work. |
| D-50 | Fixed rules on the user's computer hide emails, phone numbers, card and loyalty numbers, labelled names and postal addresses before text goes to the model. Long numbers without a label are hidden too. The app shows a short count, and a setting in `.env` can switch the protection off. Was P-24. | Uploaded receipts otherwise go to the model provider with these details in them. Rules reduce personal data but cannot promise to remove all of it. |
| D-51 | Replaced by D-55. The repair agent stays on for the pilot. It had to fix more values than it breaks and hide no mistakes. Was P-18. | On 8 real and 30 synthetic receipts it fixed three mistakes, made none and hid none. |
| D-52 | A dash in place of a quantity counts as empty and does not block confirmation. | The line total was right, but the receipt could not be confirmed. |
| D-53 | A third page, Connection, lets the user enter the address, model name and API key and test them. They stay in memory for the session. This changes D-14, D-17 and D-37. | Pilot users do not need to edit a file. Saving the key to disk from the app was rejected, because the app should not be able to change its own settings file. |
| D-54 | gpt-4.1-mini was compared with Qwen3-Next 80B and Mistral Small 3.2, and stays the default. | On real receipts it scored 92.3%, against 84.3% and 82.1%, and left mistakes unflagged on 1 of 8 receipts, against 5 of 8. Qwen was better on synthetic receipts (99.4% against 96.4%) and is the first to try again after the pilot. Qwen3.8-27B and gpt-4.1-nano were dropped: the first thinks before it answers and used up the daily limit, and the provider does not offer the second. |
| D-55 | The repair agent is off by default and stays available as a setting. Replaces D-51. | On the seven receipts of the final score it fixed nothing, made one mistake and raised the cost by about half. Over all 45 files it fixed three mistakes and made one. |
| D-56 | The app is not adjusted to the receipts of the final score. Problems found there wait until after the pilot. | The score only means something if the app has not been fitted to it. |

### Confirmed proposals

These started as proposals and were confirmed on 1 January 2027. They keep their numbers, because issues and commits refer to them.

| ID | Decision | Reason |
|---|---|---|
| P-02 | All model calls go through one connector. | The provider can change without changing the workflow. |
| P-03 | The reading method is chosen for each page, not for each file. | One PDF can mix text pages and scans. |
| P-04 | The agent never corrects errors that are printed on the document. | The result must match the document, so the user decides. |
| P-05 | LangSmith tracing and Streamlit usage statistics are switched off. | Tracing would send document content to another service. |
| P-06 | The Docker image includes RapidOCR and its models. | Nothing needs downloading on first use. |
| P-07 | Repair results also count correct values that the agent made wrong. | Shows the agent's harm as well as its benefit. |
| P-08 | A page counts as a scan only if it holds a picture and has fewer than 50 characters. | A nearly empty last page of a text PDF does not need OCR. |
| P-09 | Scans are scored against the full correct values, even where the photo cuts a value off. | Keeps the scoring simple. The report also shows how many receipts with mistakes were not flagged. |
| P-11 | Check V-9 also fails when a receipt line has no line total. | In the first full test, lines without an amount were not flagged. |
| P-12 | The seller is the shop name, not the company behind it, when both are printed. | It is the name users recognise. |
| P-13 | Code joins a row such as "1 Kg x 2.20" with the product above it. | The model sometimes returns it as a separate product. |
| P-14 | The repair agent points at a printed row, not at a field. This refines D-19 and D-32. | A product that was missed has no field to point at. |
| P-15 | If the agent leaves out a printed value, the old value stays and the rest of its answer is used. | Removing a value can make a check pass without fixing anything. Refusing the whole answer, as in the first version, also threw away good corrections. |
| P-16 | If two versions fail the same number of checks, the one with fewer doubtful fields wins, then the one closer to the printed total. This refines D-33. | Keeps a repair that helps but does not solve everything. |
| P-17 | One test run scores every receipt before and after repair. | Costs fewer tokens than two runs, and both scores start from the same model reply. |
| P-19 | A receipt that shows no VAT has no subtotal. This refines D-41. | The model sometimes made one up, and no check could catch it. |
| P-21 | Cost is shown at a published list price, in US dollars. | The provider's own price per token is not known. |
| P-22 | Models are compared only on receipts that all of them have read, with the same instructions and without repairs. | Anything else would not be a fair comparison. |
| P-23 | The three Dutch receipts are used only for the final score. | They are the only real Dutch receipts, and the app has not been adjusted to them. |
| P-25 | The agent chooses the row, and code chooses how to look at it: enlarge a photo first, then ask the model to copy it again. This refines D-19, D-32 and P-14. | In two test runs the model often asked again about damaged text, where only enlarging could help. |

## Proposed

Nothing is waiting for a decision.

## Left for later versions

- Supplier invoices, with checks V-3 and V-7
- Batch upload
- Saved ledger or archive
- Analytics and expense categories
- "Chat with your receipts"
- Second OCR engine, chosen in the settings or used as a repair action
- Stronger model as a repair action
- Fewer invented values, such as a subtotal or receipt number that is not printed. This comes first
- A calculated unit price, shown apart from the printed one (P-20)
- Qwen3-Next with its own instructions
- Hosted version and user accounts

## Dropped first if time runs short

1. Highlight boxes on the document
2. Automated GitHub check
3. Line items from scans

## Open

| ID | Question | Why it matters |
|---|---|---|
| O-05 | Does the API agreement allow this use, including commercial use later? | Needed before customer launch. |
| O-06 | Who are the first customers, and how many documents do they process each month? | Shapes the version after the pilot. |

## Changed along the way

| Earlier choice | Now |
|---|---|
| Free hosted demo on Hugging Face or Render | Local pilot, no public demo |
| Dutch and English only | Dutch, French and English |
| Synthetic documents only | Real and synthetic documents |
| Receipts and invoices in the pilot | Till receipts only |
| pip for packages | uv |
| Pilot on 2 January | 3 January |
| Single retry with a stronger model | Repair agent |
| PaddleOCR, with Tesseract as fallback | RapidOCR with PaddleOCR's models |
| Qwen as the proposed default model | gpt-4.1-mini |
| Repair agent as optional | Repair agent as a "Must", then off by default after the final score |
| Five-page interface in the mockup | Two pages for the pilot, later three |
