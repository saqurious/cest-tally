# C’est Tally: business requirements

Dec 30, 2026 · Saquib

C’est Tally turns Dutch, French and English till receipts into checked, structured data, and measures how accurately it does so. Version 1 is due Jan 3, 2027 as an internal pilot that runs locally with one Docker command. Supplier invoices and customer launch come later, with no date yet.

## Objectives

The product must save small businesses time on data entry while making errors easy to spot.

- **Reduce manual work:** replace the slow, error-prone typing of receipt details.
- **Earn trust:** flag doubtful results and report accuracy by field, language and document quality.
- **Control cost:** choose the language model on measured accuracy and cost per document.
- **Stay easy to run:** install with one command and come with clear documentation.

The assumed users are small business owners, who upload their own documents, and bookkeepers, who check and export the results.

## Scope

Version 1 reads one document at a time on the user’s own computer.

| In scope | Out of scope |
| --- | --- |
| Till receipts | Supplier invoices (later version), contracts, bank statements and other documents |
| Dutch, French and English, including documents that mix them | Other languages |
| Text-based PDFs, scans and photos | Handwritten documents |
| Two-page web interface, run locally: Verify & Audit and Accuracy report | Public demo, hosted cloud version and user accounts |
| Accuracy report with model comparison | Batch uploads, saved ledger, spending analytics and expense categories |
| Export of results as JSON and line items as CSV | Links to accounting software |

## Business requirements

“Must” items define version 1. “Should” items are dropped first if time runs short.

| ID | Requirement | Priority | Accepted when |
| --- | --- | --- | --- |
| BR-1 | Read text-based PDFs, scans and photos | Must | One sample of each type gives a valid result |
| BR-2 | Extract the fields listed under Data to extract | Must | Every result matches the agreed structure |
| BR-3 | Leave missing fields blank | Must | Missing-field tests are scored and reported |
| BR-4 | Check that line items, VAT and totals add up | Must | A document with a wrong total is flagged |
| BR-5 | Measure accuracy against known correct answers | Must | One command produces the full results table |
| BR-6 | Compare three models on accuracy and cost | Must | The accuracy report shows the chart and explains the choice |
| BR-7 | Show the document beside its extracted data | Must | A user can upload a file and read the result |
| BR-8 | Run with one Docker command | Must | A fresh copy of the repo starts on another machine |
| BR-9 | Show saved sample results without an API key | Must | Samples open with no key set |
| BR-10 | Document setup, known limits and data handling | Must | The user guide covers all three |
| BR-11 | Use a repair agent to fix results that fail a check | Must | Accuracy and cost are reported with and without the agent |
| BR-12 | Build and test automatically on every push | Should | Every release has a passing check |

## Data to extract

Version 1 fills this structure from till receipts. The invoice column is for a later version. Any field a document does not show stays blank.

| Group | Fields | Receipt | Invoice |
| --- | --- | --- | --- |
| Header | Seller, date, currency | Expected | Expected |
| Reference | Document number, due date | Optional | Expected |
| Line items | Description, quantity, unit price, line total | Expected | Expected |
| Adjustments | Discounts, deposits | Optional | Optional |
| VAT | Rate, taxable amount and VAT amount per rate | Expected | Expected |
| Totals | Subtotal, total VAT, total to pay | Expected | Expected |
| Payment | IBAN, payment reference | Optional | Expected |

## Test data and success measures

Two test sets are scored separately, because synthetic documents are usually easier than real ones.

| Test set | Size | Correct answers | Kept in the code repository |
| --- | --- | --- | --- |
| Real grocery receipts | 10–20 | Taken from the PDF version, or typed by hand | No |
| Synthetic till receipts | 30 | Created with the document | Documents and scores |

Half of the real set is used for improvements. The other half stays untouched until the final score.

The synthetic set has 10 documents per language, and accuracy is reported for Dutch, French and English separately.

The targets below are proposals, to be confirmed after the final score.

| Measure | Clean PDFs | Scans and photos |
| --- | --- | --- |
| Header fields correct | 95% | 85% |
| Totals and VAT correct | 95% | 85% |
| Line items fully correct | 90% | 70% |
| Results in a valid structure | 100% | 100% |

**First results, 31 December 2026** (gpt-4.1-mini, without the repair agent)

| Measure, on real receipts | PDFs | Scans and photos |
| --- | --- | --- |
| Header fields correct | 94% | 100% |
| Totals and VAT correct | 86% | 92% |
| Line items fully correct | 100% | 76% |

These figures come from only eight files: four PDFs and four scans, three of which show the same purchase as a PDF. All are French. They were also used to improve the app, so they are not the final score. Five of the eight files had mistakes, and two of those five were not flagged by the checks.

**Results on 1 January 2027** (gpt-4.1-mini, with the repair agent, before personal details were hidden)

| Measure | Real PDFs | Real scans and photos | Synthetic PDFs |
| --- | --- | --- | --- |
| Header fields correct | 94% | 100% | 100% |
| Totals and VAT correct | 100% | 85% | 99% |
| Line items fully correct | 100% | 88% | 99% |

These are the same eight real files and all 30 synthetic receipts. The synthetic receipts scored 530 of 534 values: all Dutch values correct, one mistake in English and three in French. One synthetic and one real receipt had a mistake that was not flagged. On both sets together the repair agent fixed three mistakes and made none.

The results also report invented values, cost per 1,000 documents and time per document. Missing a target does not block the pilot, but the release notes must explain why.

## Constraints

- **Technology:** Python, LangGraph to run the steps, text recognition (OCR) with RapidOCR followed by a language model, a Streamlit interface and one Docker container.
- **Models to compare:** gpt-4.1-mini is the default, compared with gpt-4.1-nano and Qwen3.8-27B. The provider and model are set in a local .env file, so they can change without a code change.
- **Privacy:** names, contact details, loyalty numbers, card details, payment references and barcodes are removed from real test documents. The pilot uses only these and synthetic documents. The app hides personal details in the text before it goes to the model provider, but fixed rules cannot find all of them. Customer documents will contain personal data, so customer launch needs an EU-hosted model provider, a data processing agreement and a deletion policy.
- **Test documents:** real documents stay out of the code repository and its history.
- **Secrets:** the API key and any private API address are never stored in the code, the Docker image or the repo.
- **Time:** four days of about eight hours each.

## Delivery plan

Each day ends with something that works.

1. **Dec 31, 2026, extraction (done):** agree the data structure, create the synthetic documents and build the fixed workflow for text-based PDFs. Done when one PDF per language gives correct results.
2. **Jan 1, 2027, scans and scoring (mostly done on Dec 31):** add OCR, prepare the correct answers for the real documents and score both test sets. Done when the first accuracy figures exist. Still open: more real receipts, ideally Dutch, and a new full run on the synthetic set.
3. **Jan 2, 2027, improvement:** fix the largest failures, build the repair agent and compare the models. Done when the accuracy report shows results with and without the agent.
4. **Jan 3, 2027, internal pilot:** connect the two pages to real results, then finish the Docker setup, user guide and release notes. Done when a fresh copy runs with one command.

The plan has no spare time, so all “Should” items are dropped first if work runs late. If line items from scans still score poorly by midday on day 3, they move to a later version.

Customer launch follows the pilot once three conditions are met:

- The accuracy targets are confirmed and reached.
- The privacy conditions under Constraints are in place.
- The API agreement allows commercial use.

## Risks

| Risk | Effect | Response |
| --- | --- | --- |
| Faded or creased receipts are misread | Low scores on scans | Report scans separately and test sending the image straight to the model |
| The model invents missing values | Wrong data looks correct | Score blank fields and flag totals that do not add up |
| Typing correct answers takes too long | Less time for improvements | Start with 10 real documents |
| Personal data is exposed | Privacy breach and loss of trust | Redact test documents and meet the privacy conditions before customer launch |
| Four days is too short | Incomplete pilot | Drop “Should” items first |
| The repair agent invents a value to make totals match | Wrong data passes the checks | Accept only values found on the document, and test with and without the agent |

## Open questions

- [ ] Does the API key’s owner allow commercial use in this product?
- [ ] Where does the current API provider process data, and does it offer a data processing agreement?
- [ ] Who are the first customers, and how many documents do they process each month?
