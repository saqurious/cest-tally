# C'est Tally: user guide

C'est Tally reads a Dutch, French or English till receipt, checks the amounts, and lets you correct and export the result. This guide is for the internal pilot.

- [Start the app](#start-the-app)
- [Read a receipt](#read-a-receipt)
- [Take a good photo](#take-a-good-photo)
- [What the checks mean](#what-the-checks-mean)
- [Your data](#your-data)
- [Known limits](#known-limits)
- [If something goes wrong](#if-something-goes-wrong)

## Start the app

You need Windows, a copy of the project folder, and an API key with its address and model name. The sample receipts also work without a key.

**1. Start the app** in one of two ways. Open PowerShell in the project folder first.

| | With Docker | Without Docker |
| --- | --- | --- |
| Needs | Docker Desktop, already running | uv |
| First time | Nothing extra, but the first start takes several minutes | `.\scripts\dev.ps1 setup` |
| Start | `.\scripts\dev.ps1 docker` | `.\scripts\dev.ps1 run` |

**2. Open http://localhost:8501** in your browser. Only your own computer can reach the app.

**3. Connect a model.** Open **Connection** on the left, fill in the address, model name and API key, and press **Test and use**. The test sends one made-up receipt line. Your entries are forgotten when you reload or close the page.

To avoid typing them each time, save them in a file instead:

```powershell
Copy-Item .env.example .env
notepad .env
```

Fill in `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL`, save, and restart the app. Keep this file to yourself, and never share or commit it.

To stop the app, press `Ctrl+C` in PowerShell. Use one way at a time, because both use the same address.

## Read a receipt

1. **Upload** a PDF, JPG or PNG under "Upload a till receipt" on the left. The limits are 10 MB and 5 pages, one receipt at a time. To try the app first, pick a receipt under "Or open a sample".
2. **Wait** while the steps are shown. In our tests a PDF took about 5 to 20 seconds, and a photo 10 to 60 seconds.
3. **Compare** the data on the right with the receipt on the left. Orange warnings (⚠) show what to look at first.
4. **Correct** what is wrong. Click a cell to change it, empty it if the value is not on the receipt, or add a missing line at the bottom of the table.
5. **Press Recheck** to run the checks again with your corrections.
6. **Press Confirm** when everything is right. The button works only when no check fails and no value is marked as unreadable.
7. **Download** the full result as JSON, or the products as CSV for Excel.

The file name shows the status: `_verified` after you confirm, `_needs_review` before that. Nothing is saved in the app, so download the result before you open another receipt or close the page.

## Take a good photo

Most mistakes in our tests came from photos, above all from amounts cut off at the edge. If you can get the receipt as a PDF from the shop, use that.

- **Show the whole receipt,** with a little space on all sides. Check the right edge, where the amounts are.
- **Lay it flat** on a dark, plain surface. Smooth out folds, because a crease can turn a 9 into an 8.
- **Hold the phone straight above it,** in good light, without your shadow on the paper.
- **Zoom in on the photo** before you upload it. If you can't read a number, the app can't either.

Missing digits cannot be recovered. Take a new photo, or type the amount yourself.

## What the checks mean

| The app checks that | For example |
| --- | --- |
| Quantity times unit price is the line total | 2 × 1,25 is 2,50 |
| All lines and discounts add up to the total | A missing product shows up here |
| Each VAT amount fits its rate | 6% of 50,00 is 3,00 |
| Subtotal and VAT fit the total | Only if the receipt shows a subtotal without VAT |
| The date is valid and not in the future | |
| The IBAN is valid | Only if there is one |
| Shop, date, total and all line totals are filled in | |

Differences of up to €0.05 are accepted as rounding. A check is skipped when the receipt does not show the values it needs.

**Passing every check does not prove that a receipt is right.** No calculation can catch a wrong shop name, product name, receipt number or missing quantity. Always look at those yourself.

**If the receipt itself is wrong,** keep the printed values. The receipt then can't be confirmed, but you can download it with the status `_needs_review`.

## Your data

| What | Where it goes |
| --- | --- |
| The receipt file or photo | Stays on your computer |
| The text of the receipt | Goes to the model provider you connected, after personal details are hidden |
| The result | Stays in memory until you open another receipt or close the page. Downloads are saved on your computer |
| Your API key | Stays in memory, or in `.env` if you saved it there. It is sent only to that provider |

Before the text is sent, the app hides emails, phone numbers, card and loyalty numbers, names beside a label such as "Kassier", street addresses, and long numbers without a label. The page shows how many details were hidden.

**The protection can miss things,** such as a name without a label or a detail that was read badly. During the pilot, cover personal details on real receipts before you upload them. Downloaded files can contain everything that was read, so store them with care.

## Known limits

- Only till receipts. Invoices, handwritten documents and other languages are not supported.
- Small, creased, faded or cut-off photos give more mistakes than PDFs.
- A quantity can come out empty, without a warning, when it is misread.
- A subtotal, total VAT or receipt number can be filled in that is not on the receipt. The checks do not always notice this.
- A receipt number printed under a column heading, as on Carrefour receipts, can be missed.
- A discount that is mentioned twice on the receipt can be listed twice.
- The same receipt can give slightly different results when you read it again.

The **Accuracy report** page shows how the app scored in the saved tests, including every mistake. On a new copy of the project it stays empty until someone runs a test.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| "No readable text was found" | Take a clearer photo |
| "This doesn't look like a till receipt" | Check that you uploaded a receipt, not an invoice or a payment slip |
| "No model is connected" | Fill in the Connection page, or open a sample |
| "The model call failed" | Press Test and use on the Connection page to see the reason. It is often a usage limit |
| "The model's answer could not be used" | Remove the file and upload it again |
| "This PDF is damaged or locked" | Save the PDF again without a password, or upload a photo |
| "The file is larger than 10 MB" or "more than 5 pages" | Upload a smaller file, or only the pages with the receipt |
| Confirm stays grey | Correct or empty the values with an orange warning, then press Recheck |
| "failed to connect to the docker API" | Start Docker Desktop, wait until it is running, then try again |
| The page does not open | Use http://localhost:8501, and check that PowerShell is still running the app |
