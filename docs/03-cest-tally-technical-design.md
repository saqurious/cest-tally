# C’est Tally: technical design

Dec 30, 2026 · Saquib

C’est Tally is one Python application in one Docker container. A LangGraph workflow processes each document, and both the Streamlit interface and the accuracy tests use that same workflow. This design implements the [functional requirements](02-cest-tally-functional-requirements.md).

## Architecture

```mermaid
flowchart TD
    UI["Streamlit interface<br/>three pages"] --> W
    T["Accuracy test command<br/>scores and saved reports"] --> W
    W["LangGraph workflow<br/>Intake, Read, Protect, Extract, Normalise, Validate, Repair, Finalise"]
    W --> O["OCR connector<br/>PaddleOCR models, run by RapidOCR"]
    W --> M["Model connector<br/>provider set in .env"]
    W --> R["Fixed rules<br/>conversion and checks"]
    M --> P["Model provider API<br/>outside the computer"]
```

Only the model provider sits outside the computer. The OCR engine and the model can each be replaced without changing the workflow. There is no separate backend or database, because the pilot has one user at a time and stores nothing.

## Workflow

Each step does one job, reads the shared record and adds its result to it. The [functional requirements](02-cest-tally-functional-requirements.md) show the same flow as a diagram.

| Step | What it does | What it adds |
| --- | --- | --- |
| 1. Intake | Checks file type, size and page count | File details, or a rejection reason |
| 2. Read | Gets text by page, directly or with OCR, and rebuilds the rows | Text with positions |
| 3. Protect | Hides personal details in the text | Text without them, and how many were hidden |
| 4. Extract | Asks the model to fill the fields | Values as printed |
| 5. Normalise | Converts amounts, dates and codes | Converted values |
| 6. Validate | Runs the seven receipt checks (V-1 to V-9, without V-3 and V-7) | Pass, fail or skipped for each check |
| 7. Repair | Chooses one printed row and looks at it again | New values and an attempt record |
| 8. Finalise | Picks the best version and adds flags | Result for the screen and export |

**Routing rules**

- After Intake: a rejected file goes straight to Finalise.
- After Read: a document with too little text goes to Finalise with a request for a clearer scan.
- After Extract: a document that is not a till receipt goes to Finalise with no data.
- After Validate: go to Finalise if no check fails, the agent is switched off or a repair limit is reached. Otherwise go to Repair.
- After Repair: return to Normalise, so every repaired value is converted and checked again.

A user correction starts a shorter route: Normalise, Validate, Finalise. The model is not called.

## Data

One shared record travels through the workflow. It exists only in memory and only for the document being processed.

| Part of the record | Contents |
| --- | --- |
| Document | File name, type, page count and page images |
| Text | Rows, words, positions and reading method for each page |
| Extraction | Every field, in the structure below |
| Checks | Result, fields involved and reason for each check |
| Attempts | Failed check, action, target, row and outcome of each repair |
| First and best version | The extraction before any repair, and the best one so far |
| Usage | Model calls, tokens, cost and time |
| Status | Processing, needs review, ready to confirm, verified or failed |

### How each value is stored

Every extracted value keeps its history, so an error can be traced to the step that caused it.

| Part of a value | Example |
| --- | --- |
| Printed value | 1.234,56 |
| Converted value | 1234.56 |
| Location | Page 1, row 14 |
| Source | Model, repair agent or user |
| Before | The printed value that a repair replaced |
| Flag | Blank, or the reason for doubt |

### Conversion rules

- Amounts are stored as exact decimals, never as floating-point numbers.
- When an amount has both a point and a comma, the last one is the decimal mark.
- When an amount has only one mark, two digits after it mean decimals and three digits mean thousands.
- Weights and unit prices are the exception: 0,482 kg means 0.482, and a unit price of 0,981 means 0.981.
- Dates are read as day, month, year. A date that is impossible in that order is flagged, not guessed.
- An unreadable value keeps its printed form and is flagged. A dash in place of a quantity counts as no quantity.

Pydantic defines and enforces the structure. The field list is in the functional requirements under Output data.

## Reading documents

The reading method is chosen for each page, because one PDF can mix text pages and scans.

1. Try to read the page’s text directly with pdfplumber.
2. If the page holds a picture and fewer than 50 readable characters, turn it into an image with pypdfium2 at 300 dpi and use OCR.
3. For OCR pages, undo the tilt and bend of the page. The slope of the longer texts shows how the page leans at each place.
4. Rebuild the printed rows from the word positions.

**Rebuilding rows:** words whose vertical centres are within half a line height belong to the same row. They are sorted from left to right, and wide gaps are kept as column breaks. This keeps “MELK” and “1,29” together.

**OCR engine:** PaddleOCR’s models, run by RapidOCR. The models come with the package, so nothing is downloaded, and PaddleOCR’s own large framework is not needed. The connector takes an image and returns texts with their positions.

The 50-character limit and the half-line distance are starting values, to be adjusted on the test documents.

## Model connection

All model calls go through one connector. The API address, key and model name are set in the .env file, so changing them needs no code change if the API follows the OpenAI format, and one new connector if it does not.

| Topic | Design |
| --- | --- |
| Input | Rebuilt rows with row numbers, plus the field structure |
| Output | Values as printed, each with its row number |
| Structure | The model is asked for JSON, which Pydantic checks |
| Invalid reply | One new request that names the error, then a failure |
| Randomness | Temperature 0. Answers can still differ slightly between runs |
| Thinking | A model that answers directly is preferred. Provider options, such as switching thinking off, can be set in .env |
| Slow or failed calls | 60-second limit and two retries with a short wait |
| Cost | Calculated from tokens and the price list in `cest_tally/models/settings.py` |

The instructions tell the model to copy, not calculate, and to leave missing fields blank. Document text is clearly marked as data, so text on a receipt cannot act as an instruction. Each version of the instructions has a number, which is saved with every test result.

**Split products:** the model sometimes returns one product as two, for example the name and then “1 Kg x 2.20”. Code joins these again before the values are converted.

## Repair agent

The agent decides where to look. Fixed code decides how, carries it out, checks the result and decides when to stop.

**What the agent receives:** the rows of the receipt, the data, the failed checks with their printed rows, and its earlier attempts.

**What it returns:** one printed row, what that row holds (a product, an adjustment, a VAT line or a single field) and a short reason.

| Way to look again | When it is used | What the code does |
| --- | --- | --- |
| Read the row again | First, on photos and scans. It helps when the text is damaged, such as “1,Z9” | Cuts out a strip that follows the bend of the row, doubles its size, runs OCR again and has the row copied from the new text |
| Ask again | On PDFs, and on photos when reading again did not help | Sends the rows around it and has that one row copied again |

A product that was missed has no field yet, so the agent points at a row. Code then changes the line that belongs to that row, or adds a new one in its printed place.

**Rules enforced by code**

1. Only a printed row and a known target are accepted. Any other reply counts as a failed attempt.
2. The same row is not looked at twice in the same way.
3. A new value must be printed in the rows that were looked at. Otherwise it is rejected.
4. If an answer leaves out a printed value, the old value stays, because removing it would switch off a check. It goes only if it was used more often than it is printed.
5. The version with the fewest failed checks is kept. If two are equal, the one with fewer doubtful fields wins, then the one closer to the printed total. If those are equal too, the earlier one stays.
6. The agent stops after three attempts, at the cost limit or when a model call fails.
7. Values corrected by a user are never sent to the agent.

**When the document itself is wrong:** a receipt can contain a real printing or calculation error. The agent must not correct it. If the values match the document but the sums do not, the result is flagged for the user.

The cost limit is three times the cost of that document’s first extraction. The agent is off by default. `REPAIR_ENABLED=true` in .env switches it on.

## Interface

The existing Streamlit code provides the layout. Its fixed sample values are replaced by one result object, which feeds every card, table, total and download on the page.

### Verify & Audit

| Part of the page | Behaviour |
| --- | --- |
| Upload | Starts the workflow and shows the current step |
| Badge | Shows checks passed, such as “6 of 7 checks passed”, in place of OCR confidence |
| Document preview | Shows page images for PDFs as well as photos |
| Fields and line items | Editable. “Recheck” runs the short route |
| Flags | Amber, with the reason beside the field |
| Agent changes | Show the old value and the new value |
| Totals | Show printed and calculated totals separately when they differ |
| Confirm | Marks the result as verified only if no check fails |
| Download | Exports the full result as JSON or the line items as CSV, with a “needs review” status if it is not verified |

The current result is held in Streamlit’s session, so edits survive a page change. It is lost when the browser page is refreshed or the app stops.

Text from documents is never inserted into the page as raw HTML. Three pages use Streamlit’s built-in navigation, and unfinished pages are not listed.

### Connection

| Topic | Behaviour |
| --- | --- |
| Where it is kept | In memory for this session. Reloading the page brings back the settings in .env |
| Test | One made-up receipt line. The new settings are used only if the amount is copied correctly |
| Key | Never shown, logged or written to disk. The provider’s own error text is not shown either, because it can repeat part of the key |
| New address | Needs its own key, so the key from .env never goes to another address. Only https is accepted, except for a model on the same computer |
| Accuracy tests | Always use .env |

### Accuracy report

This page only displays saved test reports. It does not start test runs, which could be slow and costly.

| Part of the page | Behaviour |
| --- | --- |
| Test set and test run | Shows the newest run first. Reports from before 31 December 2026, 16:25 have another format and are not listed |
| Targets | A chart for PDFs and one for scans, with the target marked |
| Repair agent | The same receipts before and after repair, with mistakes fixed, made and hidden |
| Models compared | Uses only receipts that every model has read with the same instructions, before repair |
| Cost | Tokens times a published list price, for 1,000 receipts |
| Mistakes | The expected and the read value. On real receipts these are private, so the app is reachable only from the user’s own computer |

## Accuracy testing

One command runs a test set through the workflow, scores it and saves a report.

**Test documents:** each has a matching file with the correct answers in the output structure. A scan shares its answers with the PDF of the same purchase. Real receipts are redacted first and stay in a folder that Git ignores.

| Set | Folder | Command |
| --- | --- | --- |
| Synthetic | samples/synthetic | `uv run python -m evaluation.run_eval` |
| Real, for improvements | private/redacted | `uv run python -m evaluation.run_eval real` |
| Real, final score | private/holdout | `uv run python -m evaluation.run_eval final` |

**Synthetic documents:** a generator creates the answers first, then prints them as a PDF. Copies that imitate scans, by rotating, blurring, fading or creasing them, are planned but not built. A fixed starting number makes every run produce the same set.

| Run | Purpose |
| --- | --- |
| Three models, agent off, on 10 synthetic receipts and the real ones | Compare models on accuracy and cost |
| Best model, agent on | Measure what the repair agent adds. One run scores each receipt before and after repair |
| Best model, untouched real documents | Final score, run once at the end |

Each run saves its own report, with the start date and time in its name. A run that stops at a usage limit continues in the same report. A report stores scores, mistakes, tokens, time, model, instruction version and date, and counts how many receipts with mistakes were not flagged. Reports on real receipts show the values that were wrong, so they stay in the private folder. The scoring rules are in the functional requirements.

The repair comparison also counts correct values that the agent made wrong, not only the ones it fixed.

## Code layout

The interface and the tests depend on the workflow. The workflow never depends on them.

| Folder | Contents |
| --- | --- |
| app | Streamlit pages, styling and logo |
| cest\_tally/workflow | LangGraph steps, routing and shared record |
| cest\_tally/reading | PDF text, OCR, page flattening and row rebuilding |
| cest\_tally/models | Data structure, settings, model connector and numbered instructions |
| cest\_tally/rules | Conversion and validation checks |
| cest\_tally/repair | Agent choice, two ways to look again and limits |
| evaluation | Document generator, scoring and reports |
| samples | Synthetic samples with saved results |
| tests | Automated tests |
| private | Real documents and answers, ignored by Git and Docker |

## Automated tests

These tests use saved model replies, so they are fast, free and need no API key.

- **Conversion:** decimal commas, thousands marks, weights, dates and unreadable values.
- **Checks:** a passing, failing and skipped case for each of the seven receipt checks.
- **Row rebuilding:** straight, tilted and two-column examples.
- **Personal details:** made-up examples in three languages are hidden, and no value that the app needs is hidden on the 30 synthetic receipts.
- **Repair rules:** attempt limit, cost limit, repeated actions, rejected values, values that were left out, and reading a row again.
- **Scoring:** correct, wrong, missed and invented values.
- **Whole workflow:** one passing document, one repaired and one that stays flagged.

The café receipt from the interface mockup is the flagged example, because its printed total does not match its parts.

## Docker and settings

One image holds the app and RapidOCR with its built-in models, so nothing is downloaded on first use.

- No build tools are needed, because every library comes ready-made. One build stage is enough.
- The app runs as a non-administrator user that cannot change the app’s files, and has a health check.
- It is reachable only from the user’s own computer.
- uv installs the libraries at fixed versions, including Streamlit, because the styling depends on its page structure.
- Real documents, keys and Git history are excluded from the image. The container can read the saved test reports, but not the real receipts.

| Setting | Where it is kept |
| --- | --- |
| API key, address and model name | .env file or the Connection page, never in code, image or Git |
| Agent on or off | .env file, off by default |
| Limits for files, attempts, cost and time | Settings file |
| Model prices | Settings file, with the date checked |

## Privacy

Document content leaves the computer only when it is sent to the model provider.

**Hiding personal details:** the Protect step replaces them with marks such as `[PHONE]` or `[NAME]`. It uses fixed rules, runs on the user's computer and keeps the number of rows the same. Rows that the repair agent reads again get the same treatment.

| Topic | Design |
| --- | --- |
| Hidden | Emails, phone numbers, card and loyalty numbers, names beside or under a label, street addresses, and unlabelled numbers of eight digits or more |
| Kept | Amounts, dates, times and receipt numbers with a label |
| Put back | The IBAN and payment reference. The model sees `[IBAN1]`, and code puts the real value in the result |
| Known gaps | Names without a label, towns after an English address, and details that OCR misreads badly |
| Setting | `HIDE_PERSONAL_DETAILS=false` in .env switches it off |

The rules reduce personal data. They do not remove all of it, so real test receipts are still redacted by hand.


- LangGraph saves no progress, because no storage is connected to it.
- LangSmith tracing stays off, because it would send document content to another service.
- Streamlit usage statistics are switched off.
- Logs record steps, times, costs and error types, never document text or extracted values.

## Build order

Each day leaves a working version, and the riskiest connections are tried early.

1. **Dec 31, 2026 (done):** test the API, define the data structure, conversion and checks, then build the document generator and the workflow for text-based PDFs.
2. **Jan 1, 2027 (done on Dec 31):** add OCR and row rebuilding for scans, real test documents and scoring.
3. **Jan 2, 2027:** fix the largest errors, build the repair agent and run the model comparison.
4. **Jan 3, 2027:** connect both pages, finish the Docker image, run the final score and write the user guide.
