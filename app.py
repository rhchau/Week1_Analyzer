import streamlit as st

from components import (ai_chat_tab, data_upload_tab, historical_performance_tab,
                        portfolio_view_tab)
from utils.portfolio_math import analyze, fetch_quotes

st.set_page_config(page_title="Stock Analyst · US Portfolio", page_icon="📈", layout="wide")


@st.cache_data(ttl=300, max_entries=128, show_spinner=False)
def get_quotes(symbols):
    return fetch_quotes(symbols)


def main():
    state = st.session_state
    for key, default in dict(messages=[], trades=None, positions={}, summary=None).items():
        state.setdefault(key, default)
    st.caption("US EQUITIES   /   USD   /   FIFO")
    st.title("Portfolio analyst")
    upload, portfolio, history, chat = st.tabs([
        "Data Upload", "Consolidated Portfolio View", "Historical Performance", "AI Analyst Chat"
    ])
    with upload:
        ready = data_upload_tab.render()
    if not ready:
        for tab in (portfolio, history, chat):
            tab.info("Upload a valid transaction CSV in Data Upload to get started.")
        return
    symbols = tuple(sorted(state.positions))
    if symbols and portfolio.button("Refresh prices", icon=":material/refresh:"):
        get_quotes.clear(symbols)
    with st.spinner("Retrieving Yahoo Finance prices…"):
        quotes = get_quotes(symbols) if symbols else {}
    holdings, metrics = analyze(state.trades, state.positions, quotes)
    missing = sorted(set(symbols) - quotes.keys())
    if missing:
        for tab in (portfolio, history, chat):
            tab.warning("No price for " + ", ".join(missing) +
                        ". Portfolio totals are unavailable. Check symbols or refresh prices.")
    with portfolio:
        portfolio_view_tab.render(holdings, metrics)
    with history:
        historical_performance_tab.render(state.trades, metrics)
    with chat:
        ai_chat_tab.render(state.trades, holdings, metrics, quotes, get_quotes)


if __name__ == "__main__":
    main()
