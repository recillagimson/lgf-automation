"""Affiliate approvals: Apptrack Raw rows with an Affiliate Name (F) filled in."""
from datetime import date

import pytest

from app.config import Settings
from app.services import affiliate as af

TODAY = date(2026, 12, 1)
HEADER = [
    "DATE", "DATE APPROVED", "DATE PAID", "STATUS", "NAME", "AFFILIATE NAME",
    "SUCCESS FEE", "BANK", "AMOUNT REQUESTED", "AMOUNT APPROVED FOR",
    "POTENTIAL COMISSION", "INVOICE SENT?", "REP",
]


def _row(
    approved, client, affiliate, approved_amt, requested="", bank="Chase", rep="Jose", paid=""
):
    return [
        "", approved, paid, "Approved and Paid", client, affiliate, "5", bank,
        requested, approved_amt, "", "Invoice sent", rep,
    ]


def _values():
    return [
        HEADER,
        _row("11/19/26", "Client A", "Aff One", "$12,000.00"),
        _row("11/30/26", "Client B", "Aff Two", "$31,500.00"),
        _row(
            "12/1/26", "Client C", "Aff One", "$18,000.00",
            requested="$15,000.00", paid="12/3/2026",
        ),
        _row("12/1/26", "Client D", "", "$99,000.00"),          # not an affiliate deal
        _row("12/1/26", "Client E", "   ", "$99,000.00"),       # blank affiliate
        _row("12/1/26", "Aff Test", "Partner Test", "$12,000.00"),
        _row("12/7/26", "Aff Test", "Partner Test", "$18,000.00"),
    ]


def test_filter_keeps_affiliate_rows_including_test_deals():
    rows = af.affiliate_rows(_values())
    assert [r[af.COLS["client"]] for r in rows] == ["Client C", "Aff Test", "Aff Test"]


def test_header_row_is_not_a_deal():
    assert af.affiliate_rows([HEADER]) == []


def test_daily_uses_approved_amount_not_requested():
    report = af.build_daily(_values(), TODAY)
    assert (report.count, report.total) == (2, 30000.0)
    assert report.matrix[0] == ["DAILY AFFILIATE APPROVALS — 12/1/2026"]
    assert report.matrix[1] == af.DAILY_HEADER
    assert report.matrix[2] == [
        "Client C", "Aff One", "Chase", "Jose", "12/3/26", "Invoice sent", "$18,000.0",
    ]
    assert report.matrix[3][4] == ""  # no Date Paid yet
    assert report.matrix[-1][0] == "TOTAL AMOUNT APPROVED:"
    assert report.matrix[-1][-1] == "$30,000.0"


def test_daily_empty_day():
    assert af.build_daily(_values(), date(2026, 12, 2)).count == 0


def test_deals_before_program_start_are_ignored():
    assert af.build_daily(_values(), date(2026, 11, 30)).count == 0
    november = [r for r in _values() if r[1].startswith("11/")]
    assert af.build_trend(november, "weekly", today=TODAY) == []
    assert af.build_trend(november, "monthly", today=TODAY) == []


def test_weekly_trend_starts_at_first_week_and_keeps_later_zero_weeks():
    later = date(2026, 12, 22)
    values = _values() + [_row("12/22/26", "Client F", "Aff Two", "$5,000.00")]
    assert af.build_trend(values, "weekly", today=later) == [
        ("WE 12.06", 30000.0), ("WE 12.13", 18000.0), ("WE 12.20", 0.0), ("WE 12.27", 5000.0),
    ]


def test_monthly_trend():
    assert af.build_trend(_values(), "monthly", today=TODAY) == [
        ("Dec 2026", 48000.0),
    ]


def test_trend_without_deals_is_empty():
    assert af.build_trend([HEADER], "weekly", today=TODAY) == []


def test_trend_rejects_daily():
    with pytest.raises(ValueError):
        af.build_trend(_values(), "daily", today=TODAY)


def test_approvals_analysis_reads_column_j():
    from app.services.approvals_analysis import build_approvals_analysis_series

    series = build_approvals_analysis_series(
        [_row("12/1/26", "Client C", "", "$18,000.00", requested="$15,000.00")],
        "monthly", today=TODAY,
    )
    assert series[-1] == ("Dec 2026", 18000.0)
    assert Settings.model_fields["approvals_analysis_range"].default == "A1:J"
