"""FIFO arithmetic, quote retrieval and money-weighted returns."""

from collections import defaultdict, deque
from datetime import date
from decimal import Decimal

import numpy as np
import yfinance as yf
from scipy.optimize import brentq


def fifo(trades):
    lots = defaultdict(deque)
    for symbol, day, side, shares, price in trades.itertuples(index=False, name=None):
        queue = lots[symbol]
        if side == "Buy":
            queue.append([shares, price])
            continue
        remaining = shares
        while remaining and queue:
            used = min(remaining, queue[0][0])
            remaining -= used
            queue[0][0] -= used
            if not queue[0][0]:
                queue.popleft()
        if remaining:
            raise ValueError(f"{symbol} on {day}: cannot sell {shares:f} shares. "
                             f"Only {shares - remaining:f} available. Check earlier buys.")
    return {symbol: (sum(q for q, _ in queue), sum(q*p for q, p in queue))
            for symbol, queue in lots.items() if queue}


def fetch_quotes(symbols):
    """Use unadjusted closes. Never substitute zero for an unavailable price."""
    quotes = {}
    if not symbols:
        return quotes
    try:
        frame = yf.download(list(symbols), period="5d", interval="1d",
                            auto_adjust=False, progress=False, threads=4,
                            timeout=8, multi_level_index=True)
        closes = frame["Close"]
    except Exception:
        return quotes
    for symbol in symbols:
        if symbol not in closes:
            continue
        series = closes[symbol].dropna().sort_index()
        series = series[np.isfinite(series) & (series > 0)]
        if series.empty:
            continue
        quotes[symbol] = {
            "price": float(series.iloc[-1]), "as_of": series.index[-1].date().isoformat(),
            "previous": float(series.iloc[-2]) if len(series) > 1 else None,
            "previous_date": series.index[-2].date().isoformat() if len(series) > 1 else None,
        }
    return quotes


def xirr(flows):
    """Solve in log(1 + rate) space, returning None for ambiguous results."""
    net = defaultdict(Decimal)
    for day, amount in flows:
        net[day] += Decimal(str(amount))
    days = sorted(day for day in net if net[day])
    if len(days) < 2:
        return None
    amounts = np.array([float(net[d]) for d in days])
    if not amounts.min() < 0 < amounts.max():
        return None
    years = np.array([(d - days[0]).days / 365 for d in days])

    def npv(log_rate):
        exponent = -years * log_rate
        return float(np.sum(amounts * np.exp(exponent - exponent.max())))

    grid = np.linspace(-24, 24, 481)
    values = [npv(rate) for rate in grid]
    roots = [rate for rate, value in zip(grid, values) if value == 0]
    for a, b, fa, fb in zip(grid, grid[1:], values, values[1:]):
        if fa * fb < 0:
            try:
                roots.append(brentq(npv, a, b))
            except (ValueError, RuntimeError):
                return None
    return float(np.expm1(roots[0])) if len(roots) == 1 else None


def cashflows(trades):
    return [(day, q * p * (-1 if side == "Buy" else 1))
            for _, day, side, q, p in trades.itertuples(index=False, name=None)]


def analyze(trades, positions, quotes, today=None):
    today = today or date.today()
    flows = cashflows(trades)
    invested = -sum(x for _, x in flows if x < 0)
    sold = sum((x for _, x in flows if x > 0), Decimal(0))
    holdings = []
    total = Decimal(0) if positions.keys() <= quotes.keys() else None
    for symbol, (quantity, basis) in positions.items():
        quote = quotes.get(symbol, {})
        price = quote.get("price")
        value = quantity * Decimal(str(price)) if price is not None else None
        gain = value - basis if value is not None else None
        if total is not None:
            total += value
        holdings.append(dict(
            ticker=symbol, quantity=float(quantity), avg_cost=float(basis / quantity),
            price=price, value=float(value) if value is not None else None,
            gain=float(gain) if gain is not None else None,
            gain_pct=float(gain / basis * 100) if gain is not None else None,
            as_of=quote.get("as_of"),
        ))
    for row in holdings:
        row["weight_pct"] = 100 * row["value"] / float(total) if total else None
    holdings.sort(key=lambda row: row["value"] or 0, reverse=True)
    profit = sold + total - invested if total is not None else None
    rate = xirr(flows + [(today, total)]) if total is not None else None
    metrics = dict(investment=float(invested), sells=float(sold),
                   current_value=float(total) if total is not None else None,
                   total_return=float(profit) if profit is not None else None,
                   return_pct=float(profit / invested * 100) if profit is not None else None,
                   xirr_pct=100 * rate if rate is not None else None,
                   valuation_date=today.isoformat())
    return holdings, metrics


def movements(holdings, quotes):
    quantities = {h["ticker"]: h["quantity"] for h in holdings}
    result = []
    for symbol, quote in quotes.items():
        if quote["previous"] is None:
            continue
        delta = quote["price"] - quote["previous"]
        result.append(dict(ticker=symbol, **quote,
                           change_pct=100 * delta / quote["previous"],
                           estimated_impact=quantities.get(symbol, 0) * delta))
    return sorted(result, key=lambda row: abs(row["estimated_impact"]), reverse=True)
