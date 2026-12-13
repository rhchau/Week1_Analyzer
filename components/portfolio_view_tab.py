import pandas as pd
import plotly.express as px
import streamlit as st

from utils import llm_agent as ai


def usd(value):
    return "N/A" if value is None else f"${value:,.2f}"


def pct(value):
    return "N/A" if value is None else f"{value:+,.2f}%"


def render(holdings, metrics):
    total = metrics["current_value"]
    if not holdings:
        st.metric("Total current portfolio value", usd(total), border=True)
        st.info("All positions are closed. See Historical Performance for lifetime results.")
        return
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Allocation by market value")
        if total is not None:
            chart = px.pie(pd.DataFrame(holdings), values="value", names="ticker",
                           hole=.62, color_discrete_sequence=px.colors.qualitative.Safe)
            chart.update_traces(textinfo="label+percent", sort=False,
                                hovertemplate="%{label}<br>$%{value:,.2f} · %{percent}<extra></extra>")
            chart.update_layout(height=330, margin=dict(t=25, b=25, l=25, r=25),
                                showlegend=False, annotations=[dict(
                                    text=f"{len(holdings)}<br>holdings", showarrow=False, font_size=18)])
            st.plotly_chart(chart, width="stretch")
        else:
            st.info("Allocation requires prices for all positions.")
    with right:
        st.metric("Total current portfolio value", usd(total), border=True)
        st.subheader("Portfolio health")
        if not ai.configured():
            st.warning(ai.MISSING)
        elif total is not None:
            st.caption("Shares current holdings and their values with Groq.")
            signature = repr(holdings)
            if st.button("Generate summary", type="primary"):
                try:
                    with st.spinner("Reviewing allocation…"):
                        st.session_state.summary = (signature, ai.summary(holdings, total))
                except ai.AnalystError as exc:
                    st.warning(str(exc))
            saved = st.session_state.summary
            if saved and saved[0] == signature:
                with st.container(border=True):
                    st.text(saved[1])
                    st.caption(ai.DISCLAIMER)
    st.subheader("Open positions")
    labels = ["Ticker Symbol", "Current Quantity", "Avg Cost Basis", "Current Price",
              "Current Market Value", "Unrealized Profit/Gain Value", "Unrealized Profit/Gain %"]
    keys = ["ticker", "quantity", "avg_cost", "price", "value", "gain", "gain_pct"]
    config = {key: st.column_config.NumberColumn(label, format="dollar")
              for key, label in zip(keys[2:6], labels[2:6])}
    config.update(ticker=labels[0], quantity=labels[1],
                  gain_pct=st.column_config.NumberColumn(labels[-1], format="%.2f%%"))
    st.dataframe(pd.DataFrame(holdings)[keys], column_config=config,
                 hide_index=True, width="stretch")
    st.caption("Latest available Yahoo Finance prices, potentially delayed. " +
               " · ".join(f"{h['ticker']} {h['as_of'] or 'unavailable'}" for h in holdings))
