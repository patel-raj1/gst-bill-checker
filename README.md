# GST bill checker

Small businesses in India type purchase bills into their accounts by hand. One wrong digit in a GST number, the wrong kind of tax, or the same bill entered twice can hold up their tax credit or make them pay twice.

This tool reads a purchase bill with AI, checks it with ordinary code, and lets a person correct it, approve it and download the approved bills as Excel. Each bill also has a PDF report with its problems, corrections, decision and the original bill.

**Live demo:** [gst-bill-checker.vercel.app](https://gst-bill-checker.vercel.app). It opens with 14 sample bills and needs no sign-up: 10 to check yourself, and 4 already decided, with a correction, a reason and a rejected bill to look at. The first visit can take up to a minute, because the free server sleeps when nobody uses it.

## How it works

```mermaid
flowchart LR
  A[Photo or PDF] --> B[AI copies the values]
  B --> C[Code checks the values]
  C --> D[A person corrects and approves]
  D --> E[Excel file]
  D --> F[PDF report of one bill]
  D -- every correction is checked again --> C
```

The AI is only allowed to copy what is printed. It never decides whether a bill is right.

| Check | Result when it fails |
|---|---|
| GST number: layout, state code, check digit | Error |
| Quantity x rate - discount = amount, for every item | Error |
| Tax matches the taxable amount and the rates | Error |
| Items add up to the taxable amount | Warning, because a discount or freight on the whole bill is normal |
| Taxable + tax + round-off = total, within 1 rupee | Error |
| CGST and SGST inside a state, IGST between states | Error |
| Same supplier, bill number and financial year as another bill | Error |
| Tax rate allowed on the bill's own date | Warning |
| Date missing, in the future or in an earlier financial year | Warning |
| Round off of more than 1 rupee | Error |
| Amounts below zero, or a total of zero | Error |
| Supplier and buyer with the same GST number | Error |
| Buyer's GST number missing | Warning |

A bill with an open error can still be approved, but only with a written reason, which goes into the Excel file and the PDF report.

## How well the AI reads

On 23 December 2026, `gemini-3.5-flash-lite` read 1,774 of 1,775 values correctly on 45 bills, and 44 of the 45 bills had no mistake at all.

- **These bills are easier than real ones.** All 45 are invented and drawn by a computer. Photos of handwritten bills were not measured.
- **The one mistake:** the letter O in a GST number was read as a zero. The GST number check flags that number, so a person would see it.
- **The free AI is often busy.** During this run about 1 in 5 requests failed with "high demand" and had to be sent again. The app now asks up to three times, then lets the person try again or type the bill in.

`api/measure` holds invented bills with known answers: clean, tilted, blurred, dark and with planted mistakes. `python -m tools.measure` compares every value and writes the results, including every failure, to `api/measure/results.md`.

## Decisions and why

- **The AI returns text, and code turns it into numbers.** `1,00,000.50` and `Rs 500` go through the same function whether the AI read them or a person typed them. A value that makes no sense is left empty and flagged with the text the AI saw, never guessed.
- **Amounts are never floating-point numbers.** They are `Decimal` in Python, `Numeric` in PostgreSQL and text in JSON.
- **Problems are worked out on every read, not stored.** Whether a bill is a duplicate depends on the other bills, so a stored answer would go out of date.
- **An old browser tab cannot change the wrong item.** Every change says which version of the bill it was made on. If the bill has changed since, nothing is saved and the tab shows the latest version.
- **Limits are single database statements.** Two people cannot take the last free AI call of the day at the same time. There is a test that tries.
- **Each person gets 3 uploads and 3 extra tries a day**, even with a new copy of the demo. The server recognises a network address for one day, but stores only a scrambled form of it. People who share one address, such as an office, share these uploads.
- **Uploads are checked by content, not by name.** Pictures are saved again upright and without the phone's hidden details, such as location.
- **Every visitor gets a private copy** with a random key. It stops working after 24 hours and is deleted when the next visitor arrives.
- **The AI sits behind one method**, `read(content, mime)`. Tests and the sample bills never call the real service.

## Limits

- A correct check digit does not prove that a GST number is registered. That needs the government portal.
- Cess, reverse charge, credit notes (they are flagged), exports, supplies to special economic zones and bills in foreign currency are not supported.
- When a bill has several tax rates and a discount or charge on the whole bill, the tax amount is not checked.
- It does not check whether an item has the right tax rate, only whether the rate exists on that date.
- Uploads go to Google's free AI service, which may use them to improve its products. Do not upload private bills.
- This is a demo, not tax advice.

## Run it on your computer

You need Python 3.12, Node 22 and PostgreSQL 16.

```bash
# API
cd api
python -m venv venv
venv/Scripts/activate            # on Mac or Linux: source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env             # set DATABASE_URL; leave the AI key empty to use only the samples
alembic upgrade head
uvicorn app.main:app --port 8020

# Website, in a second terminal
cd web
npm install
npm run dev                      # http://localhost:5173
```

Tests: `pytest` in `api` (set `TEST_DATABASE_URL` to an empty database whose name ends in `_test`; it is wiped), and `npm test` in `web`.

## Built with

FastAPI, SQLAlchemy, PostgreSQL, React, TypeScript, Tailwind CSS and Google Gemini. It runs on the free plans of Render, Neon and Vercel.

All businesses, people and GST numbers in this repository are invented.
