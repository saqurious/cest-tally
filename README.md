# C'est Tally

Till receipt reader with evals. Reads Dutch, French and English receipts,
extracts header fields, line items, totals and VAT, checks the arithmetic, and
lets a person verify the result.

Design documents: business requirements, functional requirements, technical
design and design decisions (`01` to `04`), in `docs/`.

To use the app, see the [user guide](docs/05-cest-tally-user-guide.md).

## Quick start (Windows PowerShell)

```powershell
Copy-Item .env.example .env        # then edit .env, or use the Connection page in the app
.\scripts\dev.ps1 setup            # installs dependencies with uv
.\scripts\dev.ps1 check            # sends one made-up receipt line to your API
.\scripts\dev.ps1 test             # automated tests, no API key needed
.\scripts\dev.ps1 run              # Streamlit on http://localhost:8501
.\scripts\dev.ps1 docker           # build and run in Docker
```

Accuracy tests call the model, so they use tokens:

```powershell
uv run python -m evaluation.run_eval          # 30 synthetic receipts
uv run python -m evaluation.run_eval real     # redacted real receipts in private/redacted
uv run python -m evaluation.run_eval nl-01    # only the receipts you name
```

Each run scores the receipts before and after the repair agent.
`REPAIR_ENABLED=false` in `.env` switches the agent off, and
`HIDE_PERSONAL_DETAILS=false` sends the text with personal details in it.

## Why gpt-4.1-mini

Three models read the same receipts, and real receipts decided the choice.

| Without the repair agent | gpt-4.1-mini | Qwen3-Next 80B | Mistral Small 3.2 |
|---|---|---|---|
| Real receipts (8 files): values correct | **92.3%** | 84.3% | 82.1% |
| Real receipts with a mistake that was not flagged | **1 of 8** | 5 of 8 | 5 of 8 |
| Synthetic receipts (10): values correct | 96.4% | **99.4%** | 96.5% |
| Cost per 1,000 real receipts, at list prices | $2.83 | $2.26 | **$0.48** |
| Average time per real receipt | **19 s** | 23 s | 43 s |

Qwen won on synthetic receipts, but real ones told another story: Qwen and Mistral
often filled in values that were not printed, and the checks missed most of those.
For receipts that feed the books, an unnoticed mistake costs more than the 6 to 24
cents saved per 100 receipts.

These are small sets, and the instructions were written while testing with
gpt-4.1-mini, so Qwen may do better with its own. The reasoning is in
[design decisions](docs/04-cest-tally-design-decisions.md), D-54.

## Layout

| Folder | Purpose |
|---|---|
| `app/` | Streamlit interface: Verify & Audit, Accuracy report, Connection |
| `cest_tally/workflow/` | LangGraph graph and shared state |
| `cest_tally/reading/` | PDF text, page rendering, OCR, row rebuilding |
| `cest_tally/models/` | Data model, settings, model connector |
| `cest_tally/rules/` | Hiding personal details, normalisation and validation checks V-1 to V-9 |
| `cest_tally/repair/` | Repair agent (max 3 attempts, cost limit) |
| `evaluation/` | Synthetic receipt generator, scoring and accuracy tests |
| `samples/` | Synthetic documents and expected values (safe to commit) |
| `private/` | Real receipts. Only the redacted copies are sent to the model. Never committed, never in the image |
| `tests/` | Automated tests |
| `docs/` | Design documents |

## Rules that matter

- The API key lives only in `.env`, the shell or the app's memory. Never in code, the image or Git.
- Real documents stay in `private/`. Redact names, contact details, loyalty numbers,
  card details, payment references and barcodes first.
- Money is `Decimal`, never float. Dates are day-month-year.
- LangSmith tracing and Streamlit usage statistics stay off.
- No document content in logs.

## Author
* **Saquib** — Architecture, design decisions, security boundaries, evaluation criteria, and code review.

## AI-Assisted Development
* Code and documentation were written with Claude (Anthropic) under my direction. I made the design decisions, set the evaluation criteria, ran the accuracy tests, and reviewed the results.
