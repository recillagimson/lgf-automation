# Affiliate approvals reports (`/affiliate`, daily + weekly + monthly)

| Report | Content | Sent (ET) |
|---|---|---|
| Daily | Table of today's affiliate deals | Every day, 12:00 PM and 6:00 PM |
| Weekly | Bar chart, current week + 5 before | Monday 9:00 AM |
| Monthly | Bar chart, current month + 5 before | 1st of the month, 9:00 AM |

Source: `Apptrack Raw` rows with an **Affiliate Name (F)**, summing **Amount
Approved For (J)** by **Date Approved (B)**. Rows with the word "test" in the
client or affiliate name, and deals approved before 12/1/2026 (the tab's start),
are skipped. Charts start at the first period with a
deal. When there is nothing to show, a one-line notice posts instead.

## 1. Slack channel
1. Create the channel (for example `#affiliate-approvals`; private is safer, the
   daily report shows client names).
2. In the channel: `/invite @lgf_approval_report`
3. Channel name → **About** → copy the **Channel ID** (`C…`) at the bottom.

## 2. GitHub secret
Repo → **Settings → Secrets and variables → Actions → New repository secret**:
`AFFILIATE_CHANNEL_ID` = the channel ID. The bot token and Google credentials are
already set up (`APPROVALS_SLACK_BOT_TOKEN`, `GOOGLE_SERVICE_ACCOUNT_JSON`).

## 3. Push `main`
`affiliate.yml` must be on `main` before it can run, and Vercel must redeploy
before `/affiliate` is recognized.

## 4. Slash command
https://api.slack.com/apps → **Approvals** app → **Slash Commands → Create New
Command**, then reinstall the app if Slack asks:

| Command | Request URL | Description | Usage hint |
|---|---|---|---|
| `/affiliate` | `https://lgf-automation.vercel.app/api/slack` | Affiliate approvals report | `[daily\|weekly\|monthly]` |

It posts in the channel where it is run, so the bot must be a member there.

## 5. cron-job.org
Clone an existing working job (it keeps the PAT header) and set:

- **URL:** `https://api.github.com/repos/recillagimson/lgf-automation/actions/workflows/affiliate.yml/dispatches`
- **Method:** `POST`. **Time zone:** `America/New_York`

The repo moved from `arthur-lgf`; use the `recillagimson` URL above. A PAT made
for the old owner may return 403/404, in which case create a new one
(`SCHEDULING.md` §3) with `recillagimson` as resource owner.

| Title | Schedule | Body |
|---|---|---|
| `LGF Affiliate Daily - 12 PM ET` | Every day, 12:00 | `{"ref":"main","inputs":{"report":"daily"}}` |
| `LGF Affiliate Daily - 6 PM ET` | Every day, 18:00 | `{"ref":"main","inputs":{"report":"daily"}}` |
| `LGF Affiliate Weekly - Monday 9 AM ET` | Monday, 9:00 | `{"ref":"main","inputs":{"report":"weekly"}}` |
| `LGF Affiliate Monthly - 1st 9 AM ET` | Day 1, 9:00 | `{"ref":"main","inputs":{"report":"monthly"}}` |

## Test
**Run now** on a cron job should return **204**, and the report should post in
1–2 minutes. Then try `/affiliate weekly`. To test a past day, use Actions →
**Affiliate Approvals Report** → Run workflow with a `date`.
