from hashlib import sha256
from pathlib import Path

import streamlit as st

from utils.data_processing import display_ledger, read_csv
from utils.portfolio_math import fifo


def render():
    left, right = st.columns([3, 2], gap="large")
    with right:
        st.subheader("CSV format")
        st.caption("One trade per row • USD prices • oldest trade first for same-day orders")
        sample = Path(__file__).resolve().parents[1] / "sample.csv"
        st.code(sample.read_text(), language="csv")
        st.download_button("Download sample CSV", sample.read_bytes(), "sample.csv", "text/csv")
    with left:
        st.subheader("Import transactions")
        file = st.file_uploader("Select a transaction history", type=["csv"], max_upload_size=10)
        st.caption("Symbols go to Yahoo Finance for prices. Groq receives portfolio data "
                   "only when you request a summary or send a question.")
        st.caption("Use split-adjusted trade quantities and prices. Dividends, fees and "
                   "corporate actions are not applied automatically.")
    state = st.session_state
    raw = file.getvalue() if file is not None else None
    token = sha256(raw).hexdigest() if raw is not None else None
    if token != state.get("ledger_id"):
        state.update(ledger_id=token, trades=None, positions={}, messages=[], summary=None)
    if raw is None:
        st.info("Upload a CSV to unlock holdings, performance and chat.")
        return False
    if state.trades is None:
        try:
            trades = read_csv(raw)
            positions = fifo(trades)
        except ValueError as exc:
            st.error(str(exc))
            return False
        state.update(trades=trades, positions=positions)
    trades = state.trades
    duplicates = int(trades.duplicated().sum())
    if duplicates:
        st.warning(f"{duplicates} repeated rows found. All trades are included. "
                   "Remove accidental duplicates from the CSV and upload again.")
    st.divider()
    cols = st.columns([1, 1, 2.4, 1, 1])
    for col, label, value in zip(cols, ["Transactions", "Tickers", "Date range", "Buys", "Sells"],
                                 [len(trades), trades.ticker.nunique(),
                                  f"{trades.date.min()} – {trades.date.max()}",
                                  (trades.transaction_type == "Buy").sum(),
                                  (trades.transaction_type == "Sell").sum()]):
        col.metric(label, str(value), border=True)
    st.subheader("Cleaned transactions")
    st.dataframe(display_ledger(trades), hide_index=True, width="stretch",
                 column_config={"price": st.column_config.NumberColumn("Price (USD)", format="dollar")})
    return True
