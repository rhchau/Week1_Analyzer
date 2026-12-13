"""Validate the entire ledger before calculating or requesting prices."""

import csv
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO

import pandas as pd

FIELDS = ["ticker", "date", "transaction_type", "quantity", "price"]


def number(value, field, line):
    try:
        result = Decimal(value)
        if (result.is_finite() and 0 < result <= Decimal("1e15")
                and result.normalize().as_tuple().exponent >= -12 and "_" not in value):
            return result.normalize()
    except InvalidOperation:
        pass
    raise ValueError(f"Row {line}: {field} must be positive and numeric "
                     "(up to 12 decimal places and 10¹⁵).")


def read_csv(raw: bytes) -> pd.DataFrame:
    try:
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = [field.strip() for field in next(reader, [])]
        if not header:
            raise ValueError("The CSV is empty. Include a header and at least one trade.")
        if sorted(header) != sorted(FIELDS):
            missing = sorted(set(FIELDS) - set(header))
            detail = f"Missing {', '.join(missing)}. " if missing else ""
            raise ValueError(detail + "Use exactly these headers: " + ",".join(FIELDS))
        records = []
        for row in reader:
            line = reader.line_num
            if not row:
                continue
            if len(row) != len(FIELDS):
                raise ValueError(f"Row {line}: expected five fields.")
            trade = dict(zip(header, map(str.strip, row)))
            symbol = trade["ticker"].upper()
            if not re.fullmatch(r"[A-Z]{1,6}(?:[.-][A-Z]{1,2})?", symbol):
                raise ValueError(f"Row {line}: enter a US ticker such as AAPL or BRK-B.")
            action = trade["transaction_type"].title()
            if action not in ("Buy", "Sell"):
                raise ValueError(f"Row {line}: transaction_type must be Buy or Sell.")
            value = trade["date"]
            try:
                if not re.fullmatch(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", value):
                    raise ValueError
                day = pd.to_datetime(value, format="mixed", errors="raise").date()
            except (ValueError, OverflowError):
                raise ValueError(f"Row {line}: invalid date. Use YYYY-MM-DD.") from None
            if day > date.today():
                raise ValueError(f"Row {line}: future transactions are unsupported.")
            records.append((symbol.replace(".", "-"), day, action,
                            number(trade["quantity"], "quantity", line),
                            number(trade["price"], "price", line)))
    except UnicodeDecodeError:
        raise ValueError("Save the CSV as UTF-8 and upload it again.") from None
    except csv.Error:
        raise ValueError("Malformed CSV. Check quotation marks and commas.") from None
    if not records:
        raise ValueError("No transactions found. Add at least one trade.")
    return pd.DataFrame(records, columns=FIELDS).sort_values(
        "date", kind="stable", ignore_index=True
    )


def display_ledger(trades):
    return trades.assign(quantity=trades.quantity.map(lambda q: format(q, "f")),
                         price=trades.price.map(float))
