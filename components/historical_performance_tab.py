import pandas as pd
import plotly.express as px
import streamlit as st

from components.portfolio_view_tab import pct, usd
from utils.data_processing import display_ledger
from utils.portfolio_math import cashflows


def render(trades, metrics):
    st.subheader("Lifetime performance")
    cards = st.columns(5)
    cards[0].metric("Total investment", usd(metrics["investment"]), border=True)
    cards[1].metric("Total sells", usd(metrics["sells"]), border=True)
    cards[2].metric("Current portfolio value", usd(metrics["current_value"]), border=True)
    cards[3].metric("Total return", usd(metrics["total_return"]),
                    pct(metrics["return_pct"]) if metrics["return_pct"] is not None else None,
                    border=True)
    cards[4].metric("XIRR · annualized", pct(metrics["xirr_pct"]), border=True)
    if metrics["xirr_pct"] is None:
        st.info("XIRR needs a complete valuation and a unique solvable rate across dated cash flows.")
    st.subheader("Cumulative net investment")
    st.caption("Cash spent on purchases less sale proceeds. Excludes changes in market prices.")
    data = pd.DataFrame([(d, -float(v)) for d, v in cashflows(trades)], columns=["Date", "USD"])
    daily = data.groupby("Date", as_index=False).sum()
    daily["USD"] = daily.USD.cumsum()
    chart = px.line(daily, x="Date", y="USD", line_shape="hv", markers=True,
                    color_discrete_sequence=["#0d9488"])
    chart.update_layout(height=290, margin=dict(t=10, b=5), xaxis_title=None,
                        yaxis_title=None, yaxis_tickprefix="$", yaxis_tickformat=",.2f")
    st.plotly_chart(chart, width="stretch")
    st.subheader("Transaction history")
    ledger = display_ledger(trades)
    ledger["Cash flow"] = [float(v) for _, v in cashflows(trades)]
    st.dataframe(ledger, hide_index=True, width="stretch",
                 column_config={k: st.column_config.NumberColumn(k.title(), format="dollar")
                                for k in ("price", "Cash flow")})
