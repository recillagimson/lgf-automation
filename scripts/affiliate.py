"""Standalone CLI: post an affiliate approvals report to Slack.

  --kind daily     table of the affiliate deals approved today (or --date)
  --kind weekly    bar chart, current week plus the 5 before it
  --kind monthly   bar chart, current month plus the 5 before it

Runs from .github/workflows/affiliate.yml (cron-job.org and /affiliate).

Required env (or CLI args):
  GOOGLE_APPLICATION_CREDENTIALS  path to service-account JSON
  SLACK_BOT_TOKEN                 (when --output=slack)
  SLACK_CHANNEL_ID                (when --output=slack)
Optional env: KIND, REPORT_DATE (M/D/YYYY), OUTPUT, OUT_PATH.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import get_settings
from app.services.affiliate import build_daily, build_trend
from app.services.approvals import format_date_us, parse_date
from app.services.chart_renderer import render_bar_chart
from app.services.renderer import render
from app.services.screenshot import ScreenshotError, snapshot_html
from app.services.sheets import SheetAccessError, fetch_values
from app.services.slack import SlackUploadError, post_message, upload_png

_TITLES = {
    "daily": "Daily Affiliate Approvals",
    "weekly": "Weekly Affiliate Approvals Trend",
    "monthly": "Monthly Affiliate Approvals Trend",
}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Post an affiliate approvals report.")
    parser.add_argument(
        "--kind",
        choices=["daily", "weekly", "monthly"],
        default=os.getenv("KIND") or "daily",
    )
    parser.add_argument(
        "--date",
        default=os.getenv("REPORT_DATE") or None,
        help="M/D/YYYY to report as of (default: today in REPORT_TZ).",
    )
    parser.add_argument(
        "--output", choices=["file", "slack"], default=os.getenv("OUTPUT") or "slack"
    )
    parser.add_argument("--out-path", default=os.getenv("OUT_PATH") or "affiliate.png")
    return parser.parse_args()


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()

    if args.date:
        today = parse_date(args.date)
        if today is None:
            print(f"::error::invalid date '{args.date}'; use M/D/YYYY.", file=sys.stderr)
            return 2
    else:
        try:
            today = datetime.now(ZoneInfo(settings.report_tz)).date()
        except ZoneInfoNotFoundError as exc:
            print(f"::error::bad REPORT_TZ '{settings.report_tz}': {exc}", file=sys.stderr)
            return 2

    try:
        values = fetch_values(
            spreadsheet_id=settings.approvals_analysis_spreadsheet_id,
            range_a1=settings.affiliate_range,
            sheet_name=settings.approvals_analysis_sheet_name,
            gid=settings.approvals_analysis_gid,
            source="api",
            credentials_path=settings.google_application_credentials,
        )
    except SheetAccessError as exc:
        print(f"::error::sheet_access: {exc}", file=sys.stderr)
        return 2
    if not values:
        print("::error::sheet_access: sheet returned no values", file=sys.stderr)
        return 2

    title = _TITLES[args.kind]
    html, selector = None, None
    if args.kind == "daily":
        caption = f"*{title}* — {format_date_us(today)}"
        empty_text = f"No affiliate approvals for {format_date_us(today)}."
        report = build_daily(values, today)
        # Count only: this repo's Actions logs are public.
        print(f"{title}: {report.count} deal(s).")
        if report.count:
            html = render(report.matrix, theme="dark_green", title=title)
    else:
        caption = f":bar_chart: *{title}*"
        empty_text = f"No data yet for {title}."
        series = build_trend(
            values,
            args.kind,
            today=today,
            weekly_weeks=settings.approvals_analysis_weekly_weeks,
            monthly_months=settings.approvals_analysis_monthly_months,
        )
        print(f"{title}: {len(series)} bar(s).")
        if series:
            first, last = series[0][0], series[-1][0]
            subtitle = first if first == last else f"{first} – {last}"
            html = render_bar_chart(series, title=title, subtitle=subtitle)
            selector = "#chart"

    token, channel = settings.slack_bot_token, settings.slack_channel_id

    if html is None:
        print(empty_text)
        if args.output == "slack":
            try:
                post_message(token=token, channel=channel, text=empty_text)
            except SlackUploadError as exc:
                print(f"::error::slack_post_failed: {exc}", file=sys.stderr)
                return 4
        return 0

    try:
        kwargs = {"selector": selector} if selector else {}
        png = await snapshot_html(
            html,
            viewport_width=settings.viewport_width,
            viewport_height=settings.viewport_height,
            **kwargs,
        )
    except ScreenshotError as exc:
        print(f"::error::screenshot_failed: {exc}", file=sys.stderr)
        return 3

    if args.output == "file":
        out = Path(args.out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png)
        print(f"Wrote {out}.")
        return 0

    try:
        upload_png(
            png,
            token=token,
            channel=channel,
            filename=f"affiliate-{args.kind}.png",
            initial_comment=caption,
        )
    except SlackUploadError as exc:
        print(f"::error::slack_upload_failed: {exc}", file=sys.stderr)
        return 4
    print("Uploaded to Slack.")
    return 0


def main() -> int:
    return asyncio.run(_run(_parse_args()))


if __name__ == "__main__":
    sys.exit(main())
