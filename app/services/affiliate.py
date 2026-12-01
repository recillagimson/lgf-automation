"""Shape Apptrack Raw rows into the daily / weekly / monthly affiliate reports.

Same rule as the AFFILIATE APPROVALS TREND tab (gid 1230364393): sum J Amount
Approved For by B Date Approved, only where F Affiliate Name is filled in. Unlike
the tab, test deals are dropped.
"""
from __future__ import annotations

import re
from datetime import date

from app.services.approvals import (
    ApprovalsReport,
    _cell,
    format_date_us,
    parse_amount,
    parse_date,
)
from app.services.approvals_analysis import build_approvals_analysis_series

# 0-based indices within an A:M fetch of Apptrack Raw.
COLS: dict[str, int] = {
    "date_approved": 1,   # B
    "client": 4,          # E
    "affiliate": 5,       # F
    "bank": 7,            # H
    "amount": 9,          # J Amount Approved For (I is Amount Requested)
    "invoice_sent": 11,   # L
    "rep": 12,            # M
}

DAILY_HEADER = ["CLIENT", "AFFILIATE", "BANK", "REP", "INVOICE\nSENT", "AMOUNT"]

# The tab starts here; earlier affiliate-tagged deals are not reported.
PROGRAM_START = date(2026, 12, 1)

_TEST_RE = re.compile(r"\btest\b", re.IGNORECASE)


def affiliate_rows(values: list[list[str]]) -> list[list[str]]:
    """Deals with an affiliate approved on or after ``PROGRAM_START``, minus rows
    whose client or affiliate contains the word "test"."""
    rows = []
    for row in values:
        affiliate = _cell(row, COLS["affiliate"])
        approved = parse_date(_cell(row, COLS["date_approved"]))
        if not affiliate or approved is None or approved < PROGRAM_START:
            continue
        if _TEST_RE.search(affiliate) or _TEST_RE.search(_cell(row, COLS["client"])):
            continue
        rows.append(row)
    return rows


def build_daily(values: list[list[str]], day: date) -> ApprovalsReport:
    """Renderer-ready table of the affiliate deals approved on ``day``."""
    matrix = [[f"DAILY AFFILIATE APPROVALS — {format_date_us(day)}"], list(DAILY_HEADER)]
    count, total = 0, 0.0
    for row in affiliate_rows(values):
        if parse_date(_cell(row, COLS["date_approved"])) != day:
            continue
        amount = parse_amount(_cell(row, COLS["amount"]))
        count += 1
        total += amount
        matrix.append(
            [
                _cell(row, COLS["client"]),
                _cell(row, COLS["affiliate"]),
                _cell(row, COLS["bank"]),
                _cell(row, COLS["rep"]),
                _cell(row, COLS["invoice_sent"]),
                f"${amount:,.1f}",
            ]
        )
    matrix.append(["TOTAL APPROVED:", "", "", "", "", str(count)])
    matrix.append(["TOTAL AMOUNT APPROVED:", "", "", "", "", f"${total:,.1f}"])
    return ApprovalsReport(
        matrix=matrix, count=count, total=total, start_date=day, end_date=day
    )


def build_trend(
    values: list[list[str]],
    kind: str,
    *,
    today: date,
    weekly_weeks: int = 6,
    monthly_months: int = 6,
) -> list[tuple[str, float]]:
    """``[(label, amount), …]`` oldest-first, through the current week/month.

    Leading zero periods are trimmed so the chart starts at the program's first
    deal; ``[]`` when the window has no deals.
    """
    series = build_approvals_analysis_series(
        affiliate_rows(values),
        kind,
        today=today,
        cols=COLS,
        weekly_weeks=weekly_weeks,
        monthly_months=monthly_months,
    )
    while series and series[0][1] == 0:
        series.pop(0)
    return series
