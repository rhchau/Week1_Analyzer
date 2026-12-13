import re

import pandas as pd
import streamlit as st

from utils import llm_agent as ai
from utils.portfolio_math import movements


def render(trades, holdings, metrics, quotes, get_quotes):
    left, right = st.columns([5, 1])
    left.subheader("Ask about your portfolio")
    if right.button("Clear chat"):
        st.session_state.messages = []
    st.caption(ai.DISCLAIMER + " Sending a question shares the transaction ledger, "
               "positions, performance and recent conversation with Groq.")
    if not ai.configured():
        st.warning(ai.MISSING)
        return
    daily = movements(holdings, quotes)
    if daily:
        with st.expander("Latest session · estimated contributions"):
            st.caption("Current shares × change from the previous close. Trades during "
                       "the session can change the actual result. Only priced pairs are shown.")
            frame = pd.DataFrame(daily).rename(columns={
                "ticker": "Ticker", "previous_date": "Prior session", "previous": "Prior close",
                "as_of": "Latest session", "price": "Latest price", "change_pct": "Change",
                "estimated_impact": "Estimated impact",
            })
            config = {name: st.column_config.NumberColumn(format="dollar")
                      for name in ("Prior close", "Latest price", "Estimated impact")}
            config["Change"] = st.column_config.NumberColumn(format="%.2f%%")
            st.dataframe(frame, hide_index=True, column_config=config, width="stretch")
    history = st.session_state.messages
    if not history:
        st.info("Try “Which holdings drive my gains?” or “How did my portfolio move today?”")
    for msg in history:
        with st.chat_message(msg["role"]):
            st.text(msg["content"])
    question = st.chat_input("Ask about returns, risk or daily changes", max_chars=2000)
    if not question or not question.strip():
        return
    user = {"role": "user", "content": question}
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant"):
        with st.spinner("Checking the latest available prices and portfolio figures…"):
            # Include recently sold tickers when asked about them explicitly.
            mentioned = set(re.findall(r"[A-Z]+(?:[.-][A-Z]+)?", question.upper()))
            extra = (mentioned & set(trades.ticker)) - set(quotes)
            recent = {**quotes, **get_quotes(tuple(sorted(extra)))} if extra else quotes
            moves = movements(holdings, recent)
            try:
                answer = ai.chat(trades, holdings, metrics, moves, history + [user])
            except ai.AnalystError as exc:
                st.warning(str(exc))
                return
        answer += "\n\n" + ai.DISCLAIMER
        history.extend([user, {"role": "assistant", "content": answer}])
        st.text(answer)
