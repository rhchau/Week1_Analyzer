"""Offline checks through the real Streamlit file uploader and chat controls."""

import os
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils import llm_agent as ai
from utils.data_processing import read_csv
from utils.portfolio_math import analyze, fifo, movements, xirr

SAMPLE = Path(__file__).with_name("sample.csv").read_bytes()
HEADER = SAMPLE.splitlines()[0] + b"\n"
QUOTES = {s: dict(price=200, previous=195, as_of="2025-01-02",
                  previous_date="2024-12-31") for s in ("AAPL", "MSFT", "NVDA")}


def ledger(rows):
    return read_csv(HEADER + rows.encode())


class Calculations(unittest.TestCase):
    def test_validation(self):
        for raw in (b"", HEADER, b"ticker,date\n", HEADER + b"x,2024-01-01,Buy,2",
                    HEADER + b",2023-02-01,Buy,1,3", HEADER + b"x,2023-02-30,Buy,2,1",
                    HEADER + b"x,2024-01-01,hold,2,1", HEADER + b"x,2024-01-01,Buy,0,1",
                    HEADER + b"x,2024-01-01,Buy,1,-1", HEADER + b"x,2024-01-01,Buy,nan,1",
                    HEADER + b"x,2024-01-01,Buy,1,inf"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                read_csv(raw)

    def test_fifo(self):
        t = ledger("aaPL,2023-02-02,sell,4,12\nAapl,2023-01-01,buy,3,8\n"
                   "aapl,2023-02-01,BUY,3,10\nAAPL,2023-02-01,Buy,3,10")
        self.assertEqual(t.duplicated().sum(), 1)
        self.assertEqual(fifo(t), {"AAPL": (5, 50)})
        h, m = analyze(t, fifo(t), QUOTES)
        self.assertEqual(h[0]["avg_cost"], 10)
        self.assertEqual(h[0]["weight_pct"], 100)
        self.assertEqual(h[0]["gain"], 950)
        self.assertEqual(m["total_return"], 964)
        self.assertEqual(movements(h, QUOTES)[0]["estimated_impact"], 25)

    def test_closed_fractional(self):
        t = ledger("X,2023-01-01,Buy,.1,10\nX,2023-01-01,Buy,.2,10\nX,2024-01-01,Sell,.3,11")
        self.assertFalse(fifo(t))
        h, m = analyze(t, {}, {})
        self.assertFalse(h)
        self.assertEqual(m["current_value"], 0)
        self.assertAlmostEqual(m["xirr_pct"], 10)

    def test_oversold(self):
        for rows in ("X,2023-01-01,Sell,1,2", "X,2023-01-01,Buy,1,2\nX,2023-01-02,Sell,2,2"):
            with self.assertRaisesRegex(ValueError, "available"):
                fifo(ledger(rows))

    def test_missing_and_complete(self):
        t = read_csv(SAMPLE)
        self.assertEqual(fifo(t)["AAPL"], (7, 1015))
        _, m = analyze(t, fifo(t), {"AAPL": QUOTES["AAPL"]})
        self.assertIsNone(m["total_return"])
        self.assertIsNone(m["xirr_pct"])
        h, m = analyze(t, fifo(t), QUOTES)
        self.assertEqual(m["investment"], 4580)
        self.assertEqual(m["sells"], 540)
        self.assertEqual(m["current_value"], 3200)
        self.assertEqual(m["total_return"], -840)
        self.assertAlmostEqual(sum(r["weight_pct"] for r in h), 100)

    def test_xirr(self):
        a, b, c = [date(y, 1, 1) for y in (2022, 2023, 2024)]
        self.assertAlmostEqual(xirr([(a,-100),(b,80)]), -.2)
        self.assertIsNone(xirr([(a,-100),(a,101)]))
        self.assertIsNone(xirr([(a,-100),(b,230),(c,-132)]))
        self.assertIsNone(xirr([(a,-100),(b,-20)]))

    @patch.dict(os.environ, GROQ_API_KEY="dummy")
    @patch("utils.llm_agent.Groq")
    def test_groq_failure(self, client):
        create = client.return_value.__enter__.return_value.chat.completions.create
        create.return_value.choices = []
        with self.assertRaisesRegex(ai.AnalystError, "no text"):
            ai.summary([], 0)
        create.side_effect = RuntimeError("secret")
        with self.assertRaisesRegex(ai.AnalystError, "request failed"):
            ai.summary([], 0)


class Interface(unittest.TestCase):
    @patch.dict(os.environ, GROQ_API_KEY="dummy")
    @patch("utils.portfolio_math.fetch_quotes", return_value=QUOTES)
    @patch("utils.llm_agent.request", return_value="Example reply")
    def test_chat_context_and_reset(self, request, fetch):
        app = AppTest.from_file("app.py", default_timeout=45).run()
        app.file_uploader[0].set_value(("trades.csv", SAMPLE, "text/csv")).run()
        next(b for b in app.button if b.label == "Generate summary").click().run()
        self.assertNotIn("transactions", request.call_args.args[1])
        app.chat_input[0].set_value("What changed today?").run()
        self.assertFalse(app.exception)
        context = request.call_args.args[1]
        self.assertEqual(len(context["transactions"]), 4)
        self.assertEqual(context["recent_moves"][0]["estimated_impact"], 35)
        self.assertEqual(len(app.session_state.messages), 2)
        closed = HEADER + b"X,2023-01-01,Buy,1,5\nX,2024-01-01,Sell,1,6"
        app.file_uploader[0].set_value(("closed.csv", closed, "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.session_state.messages)
        self.assertIsNone(app.session_state.summary)
        self.assertEqual(app.metric[5].value, "$0.00")

    @patch.dict(os.environ, GROQ_API_KEY="")
    @patch("utils.portfolio_math.fetch_quotes", return_value={})
    def test_quote_failure(self, fetch):
        app = AppTest.from_file("app.py", default_timeout=45).run()
        raw = HEADER + b"IBM,2023-01-01,Buy,3,50"
        app.file_uploader[0].set_value(("quotes.csv", raw, "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[5].value, "N/A")
        self.assertTrue(any("IBM" in w.value for w in app.warning))

    @patch.dict(os.environ, GROQ_API_KEY="")
    @patch("utils.portfolio_math.fetch_quotes", return_value=QUOTES)
    def test_upload_and_reset(self, fetch):
        app = AppTest.from_file("app.py", default_timeout=45).run()
        self.assertEqual(len(app.tabs), 4)
        self.assertFalse(app.metric)
        upload = app.file_uploader[0]
        upload.set_value(("valid.csv", SAMPLE, "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 11)
        self.assertTrue(any("GROQ_API_KEY" in w.value for w in app.warning))
        self.assertEqual(len(app.get("plotly_chart")), 2)
        app.file_uploader[0].set_value(("bad.csv", HEADER, "text/csv")).run()
        self.assertTrue(app.error)
        self.assertIsNone(app.session_state.trades)
        self.assertFalse(app.metric)
