<p align="center">
  <img src="app/logo_small.png" width="120" alt="C'est Tally logo">
</p>

<h1 align="center">C'est Tally</h1>

<p align="center"><strong>Paper in. Proof out.</strong></p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-1B4332" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/LangGraph-workflow-1B4332" alt="LangGraph">
  <img src="https://img.shields.io/badge/Streamlit-interface-1B4332" alt="Streamlit">
  <img src="https://img.shields.io/badge/Docker-ready-1B4332" alt="Docker">
</p>

C'est Tally turns Dutch, French and English till receipts into checked, structured data.
A language model reads the receipt, plain code checks the arithmetic, and a person has
the last word. It also measures its own accuracy, and shows every mistake it finds.

![A receipt that does not add up is flagged, and cannot be confirmed](docs/images/verify-audit.png)

*A made-up receipt whose printed total does not match its lines. The app flags it, and it can't be confirmed.*

## At a glance

- **Reads PDFs, scans and photos,** including tilted and bent ones.
- **Hides personal details on your computer** before any text goes to the model.
- **Runs seven checks in code,** such as whether the lines add up to the total. The model never judges its own work.
- **Tested on receipts it had not been tuned for:** 88.1% of values right, and the total to pay right on all seven.
- **Works with any OpenAI-compatible model,** set up in the app or in a settings file.
- **Starts with one command,** with or without Docker.

## How it works

```mermaid
flowchart LR
    A["Receipt<br/>PDF, scan or photo"] --> B["Read<br/>PDF text or OCR"]
    B --> C["Hide<br/>personal details"]
    C --> D["Extract<br/>language model"]
    D --> E["Convert<br/>amounts, dates"]
    E --> F{"Seven<br/>checks"}
    F --> G["Review<br/>correct and confirm"]
    G --> H["Export<br/>JSON or CSV"]
    F -. optional .-> R["Repair agent"]
    R -.-> E
```

The model only copies what is printed. Converting, checking and deciding are done in code,
so a result can be explained and tested.

## Results

Seven real receipts were kept apart until the end and run once. The app was not adjusted afterwards.

| Values correct | PDFs (3) | Target | Scans and photos (4) | Target |
|---|---|---|---|---|
| Header fields | 92% | 95% | 81% | 85% |
| Totals and VAT | 80% | 95% | 82% | 85% |
| Line items | **96%** | 90% | **80%** | 70% |

Two of the six targets were met. Overall, 140 of 159 values were right. The total and the shop
name were right on every receipt. Three receipts had a mistake that no check noticed, which is
why a person confirms each result.

The set is small, and one of its four scans had been used earlier to build the page flattening.
Without it, the score is 89.4%.

## What the tests showed

**1. Synthetic receipts are not enough.** The app scored 99% on 30 synthetic receipts, 94% on the
real receipts used during development, and 88% on the ones kept apart. Only the last number says
what to expect.

**2. The best model on easy data was not the best choice.** Three models read the same receipts:

| Without the repair agent | gpt-4.1-mini | Qwen3-Next 80B | Mistral Small 3.2 |
|---|---|---|---|
| Real receipts (8 files) | **92.3%** | 84.3% | 82.1% |
| Receipts with a mistake that was not flagged | **1 of 8** | 5 of 8 | 5 of 8 |
| Synthetic receipts (10) | 96.4% | **99.4%** | 96.5% |
| Cost per 1,000 real receipts, at list prices | $2.83 | $2.26 | **$0.48** |
| Average time per real receipt | **19 s** | 23 s | 43 s |

gpt-4.1-mini is the default. In bookkeeping, an unnoticed mistake costs more than the 6 to 24
cents saved per 100 receipts. The instructions were written while testing with gpt-4.1-mini, so
Qwen may do better with its own.

**3. The repair agent did not earn its place.** It looks again at rows that fail a check. Over all
45 files it fixed three mistakes and made one, but on the unseen receipts it fixed none and raised
the cost by about half. It is built, tested and off by default.

**4. Invented values are the next problem to solve.** They caused 11 of the 19 mistakes in the
final test. In one case the model took a discount for VAT and made up a subtotal to match.

## Design choices

| Choice | Why |
|---|---|
| Checks in code, not by the model | A model should not approve its own work |
| Values copied as printed, then converted | `1.234,56` and `1,234.56` are handled by tested rules |
| Personal details hidden before the model call | Emails, phone numbers, card numbers and names stay on the computer where the rules find them |
| Nothing saved by the app | Receipts stay in memory until the user downloads the result |
| Real receipts never in Git or the Docker image | Only made-up samples are published |
| Every test run saved with its mistakes | Two versions can be compared fairly |

All decisions, including the ones that were reversed, are in the [decision log](docs/04-cest-tally-design-decisions.md).

## Try it

You need Windows PowerShell and either Docker Desktop or [uv](https://docs.astral.sh/uv/).
The sample receipts work without an API key.

**With Docker**

```powershell
.\scripts\dev.ps1 docker
```

**Without Docker**

```powershell
.\scripts\dev.ps1 setup
.\scripts\dev.ps1 run
```

Open http://localhost:8501. To read your own receipts, connect a model on the **Connection** page,
or copy `.env.example` to `.env` and fill it in. The [user guide](docs/05-cest-tally-user-guide.md)
explains the rest.

<details>
<summary><strong>Tests and settings</strong></summary>

```powershell
.\scripts\dev.ps1 test                        # automated tests, no API key needed
.\scripts\dev.ps1 check                       # sends one made-up receipt line to your model
uv run python -m evaluation.run_eval          # accuracy on 30 synthetic receipts, uses tokens
uv run python -m evaluation.run_eval real     # your own redacted receipts in private/redacted
uv run python -m evaluation.run_eval nl-01    # only the receipts you name
```

In `.env`, `REPAIR_ENABLED=true` switches the repair agent on, and `HIDE_PERSONAL_DETAILS=false`
sends the text with personal details in it.

</details>

<details>
<summary><strong>Project layout</strong></summary>

| Folder | Purpose |
|---|---|
| `app/` | Streamlit interface: Verify & Audit, Accuracy report, Connection |
| `cest_tally/workflow/` | LangGraph graph and shared state |
| `cest_tally/reading/` | PDF text, OCR, page flattening, row rebuilding |
| `cest_tally/models/` | Data model, settings, model connector |
| `cest_tally/rules/` | Hiding personal details, conversion and checks |
| `cest_tally/repair/` | Repair agent, with attempt and cost limits |
| `evaluation/` | Synthetic receipt generator, scoring and accuracy tests |
| `samples/` | Synthetic receipts and their correct values |
| `private/` | Real receipts. Ignored by Git and Docker |
| `tests/` | Automated tests |
| `docs/` | Requirements, design, decisions and guides |

</details>

## Documents

| Document | What it covers |
|---|---|
| [Business requirements](docs/01-cest-tally-business-requirements.md) | Goals, scope, targets and results |
| [Functional requirements](docs/02-cest-tally-functional-requirements.md) | What the app must do, and the checks |
| [Technical design](docs/03-cest-tally-technical-design.md) | Workflow, data, repair agent and testing |
| [Decision log](docs/04-cest-tally-design-decisions.md) | Every choice and its reason |
| [User guide](docs/05-cest-tally-user-guide.md) | Set-up, use, known limits and data handling |
| [Release notes](docs/06-cest-tally-release-notes.md) | What is in version 0.1.0 |

## Limits

- Till receipts only. Supplier invoices come later.
- A result can pass every check and still be wrong, so compare it with the receipt.
- Hiding personal details uses fixed rules. It reduces personal data, but cannot find all of it.

## Author

**Saquib** — Architecture, design decisions, security boundaries, evaluation criteria, and code review.

## AI-Assisted Development

Code and documentation were written with Claude (Anthropic) under my direction. I made the design decisions, set the evaluation criteria, ran the accuracy tests, and reviewed the results.
