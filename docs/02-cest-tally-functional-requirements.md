# C’est Tally: functional requirements

Dec 30, 2026 · Saquib

The internal pilot of C’est Tally reads one Dutch, French or English till receipt at a time, and returns structured data with any doubtful values flagged. Business goals and scope are in the [business requirements](01-cest-tally-business-requirements.md).

## Processing flow

```mermaid
flowchart TD
    A["Upload a document<br/>PDF, JPG or PNG"] --> B{"Text in the file?"}
    B -- yes --> C["Read the text directly<br/>text-based PDFs"]
    B -- no --> D["Read the image with OCR<br/>scans and photos"]
    C --> P["Hide personal details<br/>on the user's computer"]
    D --> P
    P --> E["Language model fills fields<br/>missing fields stay blank"]
    E --> F{"Checks pass?"}
    F -- yes --> G["Show the result<br/>user reviews and exports"]
    F -- no --> H["Repair agent picks a fix<br/>up to three attempts"]
    H -- check again --> F
    H -- still failing --> I["Flag doubtful fields<br/>with a reason for each"]
    I --> G
```

Every document follows the same fixed path until a check fails. The repair agent (FR-14) then chooses what to try next, and the checks run again after each attempt. The agent is off by default since the final score, and a failed check then goes straight to flagging. A setting switches it on.

## Functional requirements

“Must” items make up the pilot. “Should” items are dropped first if time runs short. The last column gives the matching business requirement.

### Upload and reading

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-1 | Accept one PDF, JPG or PNG file at a time | Must | BR-1 |
| FR-2 | Reject unsupported, damaged, locked or oversized files with a clear message | Must | BR-1 |
| FR-3 | Read text directly from PDFs that contain it | Must | BR-1 |
| FR-4 | Read scans and photos with OCR in Dutch, French and English, and correct for a tilted or bent page | Must | BR-1 |
| FR-5 | Allow the OCR engine to be changed in the settings | Later version | BR-5 |
| FR-30 | Hide personal details in the text before it goes to the model, also in rows that are read again: emails, phone numbers, card and loyalty numbers, labelled names, street addresses and unlabelled numbers of eight digits or more | Should | Privacy |
| FR-31 | Show how many details were hidden, and let the protection be switched off in the settings | Should | Privacy |
| FR-32 | Let the user enter the address, model name and API key in the app, test them, and use them until the page is closed | Should | BR-9 |

### Extraction

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-6 | Identify whether the document is a till receipt, and its main language | Must | BR-2 |
| FR-7 | Use a language model to fill the fields listed under Output data | Must | BR-2 |
| FR-8 | Recognise BTW, TVA and VAT as the same field | Must | BR-2 |
| FR-9 | Convert decimal commas and local date formats to one standard format | Must | BR-2 |
| FR-10 | Leave a field blank when the document does not show it | Must | BR-3 |
| FR-11 | Allow the API address, key and language model to be changed in the .env file | Must | BR-6 |

### Checking

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-12 | Run every check listed under Validation rules | Must | BR-4 |
| FR-13 | Flag each field involved in a failed check and say why | Must | BR-4 |
| FR-14 | Start a repair agent when a check fails | Must | BR-11 |

### Repair agent

Fixed code, never the agent, decides whether a result passes.

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-24 | Let the agent point at the printed row to read again. A photo is enlarged and read again first, then the model copies the row again | Must | BR-11 |
| FR-25 | Stop after three attempts, or earlier if repairs cost three times the first extraction | Must | BR-11 |
| FR-26 | Accept a repaired value only if it can be traced to the document, and never let the agent pass a check by leaving out a printed value | Must | BR-11 |
| FR-27 | Record the failed check, action and outcome of each attempt, without document content | Must | BR-11 |
| FR-28 | Report accuracy, cost and time with and without the agent | Must | BR-11 |

Using a second OCR engine or a stronger model as repair actions is left for a later version.

### Review and export

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-15 | Show the document beside its extracted data | Must | BR-7 |
| FR-16 | Export the result as a JSON file and the line items as a CSV file | Must | BR-7 |
| FR-17 | Open sample documents with saved results when no API key is set | Must | BR-9 |
| FR-18 | Let the user correct a value before export and rerun the checks | Must | BR-7 |
| FR-29 | Show “Verified” only after every check passes and the user confirms | Must | BR-7 |
| FR-30 | Highlight on the document where each value was found | Should | BR-7 |

### Measurement

| ID | The system must | Priority | Business need |
| --- | --- | --- | --- |
| FR-19 | Score a full test set with one command | Must | BR-5 |
| FR-20 | Report accuracy by field group, language, document type and quality | Must | BR-5 |
| FR-21 | Report real and synthetic documents separately | Must | BR-5 |
| FR-22 | Record cost and time per document for each model | Must | BR-6 |
| FR-23 | Produce a chart comparing the models on accuracy and cost | Must | BR-6 |

## Output data

Every document produces the same structure. A field that is not on the document is present but blank.

| Field | Format | Rule |
| --- | --- | --- |
| Document type | Receipt or invoice | Always filled |
| Language | nl, fr or en | The main language if several appear |
| Seller | Text | As printed |
| Document date, due date | YYYY-MM-DD | Day before month when the printed date is unclear |
| Currency | Three-letter code | EUR when the document shows € |
| Document number | Text | Keeps leading zeros |
| Line items | List | Description, quantity, unit price and line total, in printed order |
| Item quantity | Number and unit | Supports weights, such as 0.482 kg. A dash counts as empty, and an empty quantity does not stop the user from confirming |
| Adjustments | List | Discounts are negative; deposits and cash rounding are listed separately |
| VAT lines | List | Rate, taxable amount and VAT amount, one line per rate |
| Subtotal, total VAT, total to pay | Number, two decimals | As printed, never calculated by the model. The subtotal excludes VAT, so it is left out when it includes VAT or when the receipt shows no VAT |
| IBAN | Text without spaces | As printed |
| Payment reference | Text | As printed |
| Flags | List | Field name and reason for each failed check |

## Validation rules

These checks are fixed calculations, not model judgements. The pilot runs the seven that apply to receipts. V-3 and V-7 follow when invoices are added. A check is skipped when the document does not show the values it needs. Amounts may differ by up to €0.05 to allow for rounding.

| ID | Check | Applies to |
| --- | --- | --- |
| V-1 | Quantity × unit price equals the line total. Without a unit price, a quantity with decimals must have a unit such as kg | Both |
| V-2 | Line totals plus adjustments equal the total to pay, VAT included | Receipts |
| V-3 | Line totals plus adjustments equal the subtotal, VAT excluded | Invoices |
| V-4 | Taxable amount × rate equals the VAT amount, for each rate | Both |
| V-5 | Subtotal plus total VAT equals the total to pay. Without a printed total VAT, the subtotal equals the taxable amounts added up | Both |
| V-6 | The document date is valid and not in the future | Both |
| V-7 | The due date is not before the document date | Invoices |
| V-8 | The IBAN passes its standard check-digit test | Both |
| V-9 | Seller, document date, total to pay and every line total are filled | Both |

Passing every check does not prove a result is right. For example, a misread seller name breaks no calculation.

## Screens

The interface has three pages and is in English for the pilot.

**Verify & Audit**

- Upload a file from the sidebar or pick a sample.
- See total, VAT, merchant and date at the top, taken from the same result as the rest of the page.
- See the document on the left and its data on the right.
- See how many checks passed, with failed fields in amber and a short reason beside each.
- See the printed total and the calculated total separately when they differ.
- See which values the repair agent changed, when it is on.
- Correct fields and line items, which reruns the checks.
- Confirm the result and download it.

**Accuracy report**

- Choose a test set and a test run. Real and synthetic receipts are never mixed.
- See the scores by field group, language and quality, and compared with the targets.
- See accuracy, cost and time with and without the repair agent.
- See every mistake and whether the receipt was flagged.
- See the chart comparing models on accuracy and cost.
- See the test date, the model and the number of documents behind each score.

**Connection**

- Enter the address, model name and API key, and test them with one made-up receipt line.
- Use the new settings only if the test works. Otherwise see the reason in plain words.
- Keep what was entered in memory only. A key that is set in .env is never shown.

Ledger and analytics pages are left for later versions and do not appear in the sidebar.

## Error handling

A failure never shows a partial result as if it were complete.

| Situation | What the system does |
| --- | --- |
| Unsupported, damaged or locked file | Rejects it and names the reason |
| File over the size or page limit | Rejects it and states the limit |
| Little or no readable text | Asks for a clearer scan and does not call the model |
| Not a till receipt, such as an invoice | Says so and returns no data |
| Unsupported language | Warns the user and flags the whole result |
| Model reply does not match the output structure | Asks the model once more, then reports a failure |
| API unavailable or too slow | Retries twice, then shows an error and keeps the uploaded file on screen |
| API key missing or refused | Points to the Connection page. The sample documents work without a key |
| Repair agent reaches its limit | Keeps the best version so far and flags what still fails |

## Accuracy scoring

Each extracted field is compared with the known correct answer. Accuracy targets are in the [business requirements](01-cest-tally-business-requirements.md).

| Field | Counts as correct when |
| --- | --- |
| Dates, amounts, VAT, currency | It matches exactly after formatting |
| Document number, IBAN, payment reference | It matches exactly, ignoring spaces |
| Seller | It is at least 90% similar, or one name contains the other, ignoring capitals |
| Line item | Quantity, unit price and line total match, and the description is at least 80% similar |
| Field not on the document | It is left blank |

Three error types are counted separately: **wrong** (a different value), **missed** (blank but on the document) and **invented** (filled but not on the document). Extra and missing line items count as errors.

Each run saves its own report, with the date and time in the file name. A run that stops at a usage limit continues in the same report. Each report records the model, instruction version and test date, so two runs can be compared fairly.

## Quality requirements

The limits and times below are proposals, to be confirmed on the pilot computer.

| ID | Area | Requirement |
| --- | --- | --- |
| Q-1 | Limits | Accepts files up to 10 MB and 5 pages |
| Q-2 | Speed | Returns a one-page text PDF within 15 seconds and a one-page scan within 45 seconds |
| Q-3 | Privacy | Keeps documents and results in memory only, unless the user exports them |
| Q-4 | Privacy | Sends document content only to the configured model provider, without the personal details that fixed rules can find |
| Q-5 | Privacy | Writes no document content to logs |
| Q-6 | Security | Reads the API key and address from settings outside the code and Docker image |
| Q-7 | Security | Treats text inside a document as data, never as instructions to the model |
| Q-8 | Set-up | Starts with one Docker command and includes the OCR engine and languages |
| Q-9 | Reliability | Runs automated tests for the validation rules and scoring |
| Q-10 | Reliability | Builds and tests on every push to GitHub (Should, BR-12) |
| Q-11 | Documentation | Includes a user guide covering set-up, known limits and data handling (BR-10) |
| Q-12 | Architecture | Runs the steps as a LangGraph workflow and keeps its progress in memory only |
