# Week 1 Analyzer

Richard Chau’s Week 1 assignment replicates the stock portfolio analyzer project.

A personal Streamlit dashboard for a long-only US stock portfolio in USD.
Upload a transaction ledger to reconstruct holdings and review performance.
The app uses Groq for all AI features and runs the financial calculations locally.

## Run with uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and open
PowerShell in the repository root.

```powershell
uv sync --locked
uv run streamlit run app.py
```

If Streamlit asks for an email, press Enter to skip. Open the local URL printed
by Streamlit, usually http://localhost:8501. Download the example from **Data Upload**
or select the included `sample.csv`. The app only builds a portfolio from an
uploaded CSV. Stop the server with Ctrl+C.

The app uses Python 3.12 or newer. The checked-in lockfile pins dependencies.
The uv configuration uses copy mode for compatibility with OneDrive.

## Enable Groq

The dashboard and calculations work without a key. The app loads `.env`
beside `app.py`. Shell variables take precedence. To create the file if
needed, run this once from the repository root.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the local file and replace the placeholder with a
[Groq API key](https://console.groq.com/keys).

```dotenv
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.1-8b-instant
```

Select a [Groq model](https://console.groq.com/docs/models) available to your
account. If the example is restricted, try `openai/gpt-oss-20b`, the default
when the model variable is absent. Groq hosts this model. Restart Streamlit
after changing environment settings.

Keep credentials out of Git. Git ignores `.env` and personal CSVs.
Only `sample.csv` is exempt from the CSV rule, so keep
it free of personal data. OneDrive can sync ignored files. Prefer shell
variables if you need to keep secrets out of synced folders.

## Four tabs

1. **Data Upload** validates a UTF-8 CSV up to 10 MB and shows normalized trades,
   ticker and transaction counts, the date range and buy/sell counts.
2. **Consolidated Portfolio View** shows FIFO positions, current value,
   allocation and unrealized gains. **Refresh prices** bypasses the five-minute
   price cache. **Generate summary** sends only the current holdings snapshot
   and total value to Groq.
3. **Historical Performance** shows lifetime purchases, sale proceeds, open
   value, total return and XIRR. The step chart tracks cumulative purchases
   less proceeds, so price movements do not affect it.
4. **AI Analyst Chat** sends the cleaned transaction history, holdings,
   metrics, latest price comparisons and up to nine recent messages including
   your question to Groq. Try “Which positions drove the last session's loss?”
   or “How concentrated is my portfolio?” Expand the contribution table to
   check price changes. Clear chat to start over. Removing or changing the
   ledger resets analysis and messages.

Only ticker symbols are needed for Yahoo Finance lookups. The app keeps the
ledger in Streamlit session state. AI requests may incur charges or reach
Groq request limits, especially for large histories. Run locally for personal
use. There is no built-in authentication.

## Sample CSV

```csv
ticker,date,transaction_type,quantity,price
AAPL,2023-01-10,Buy,10,145.00
MSFT,2023-02-15,Buy,5,250.00
AAPL,2023-06-20,Sell,3,180.00
NVDA,2023-09-01,Buy,4,470.00
```

Use exactly the five named columns. Use ISO dates for clarity. Ambiguous
slash dates are read month-first. Future dates are rejected. Tickers and
Buy/Sell are case-insensitive. Class symbols like BRK.B become BRK-B.
Quantity and per-share price must be positive finite numbers with up to
12 decimal places. Repeated rows trigger a warning and are counted because
two identical fills may both be real. Correct accidental duplicates at source.

The example illustrates the file format. Use trade quantities and prices
adjusted consistently for any later splits. The app takes rows literally.
It does not apply splits, transfers, dividends, taxes or fees. Closed
positions remain in the transaction history.

## Calculation notes

- FIFO processes trades chronologically, preserving file order on the same
  day. Sales consume the oldest lots first. Selling more than available
  blocks the entire upload. Average cost is remaining cost divided by shares.
  The sample leaves 7 AAPL shares with $1,015 of basis, 5 MSFT and 4 NVDA.
- Unrealized gain equals market value less remaining basis. Gain percentage
  uses remaining basis. Allocation uses total market value of open positions.
- Lifetime investment sums buy costs. Total sells sums proceeds. Total return
  equals proceeds plus current value less investment. Return percentage is
  total return divided by investment times 100. Sale proceeds are not held
  as cash in the current portfolio.
- XIRR adds today's open value to dated negative buys and positive sells.
  Same-day flows are netted. The solver uses a [365-day year](https://support.microsoft.com/en-us/excel/functions/xirr-function)
  and searches for a zero of discounted cash flow using SciPy Brent solves
  over log(1 + rate) from −24 to 24. Missing prices, insufficient dates, no
  sign change, or multiple detected roots yield N/A. A finite search can miss
  closely spaced roots. Very short intervals can produce extreme annualized rates.
- yfinance supplies the latest two available daily closes within five sessions
  with auto adjustment disabled. Quotes may be delayed or stale. Compare
  displayed dates, especially on holidays. If a quote fails, totals that
  depend on it are unavailable. A fully sold portfolio has zero open value.
  Estimated daily impact uses current shares times the latest price change,
  which can differ from actual results for intraday trades. No news feed
  is connected, so the analyst cannot establish the cause of market moves.

## Project layout

```text
Week1_Analyzer/
├── app.py
├── pyproject.toml
├── uv.lock
├── README.md
├── .env.example
├── .gitignore
├── sample.csv
├── test_app.py
├── utils/
│   ├── __init__.py
│   ├── data_processing.py
│   ├── portfolio_math.py
│   └── llm_agent.py
└── components/
    ├── __init__.py
    ├── data_upload_tab.py
    ├── portfolio_view_tab.py
    ├── historical_performance_tab.py
    └── ai_chat_tab.py
```

Run the offline tests from the app directory.

```powershell
uv run --locked python -m unittest -v
```

For reference, the following uv commands initialize dependencies in a new,
empty project. Skip these for the supplied project.

```powershell
uv init --bare --python 3.12
uv add streamlit pandas numpy yfinance plotly groq python-dotenv scipy
```

## Disclaimer

For educational and informational use only. This is not financial advice.
AI responses can contain errors. Verify figures against your brokerage records.
