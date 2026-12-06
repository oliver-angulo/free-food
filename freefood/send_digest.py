"""Daily job: find free food and email it.

  python -m freefood.send_digest            # send to DIGEST_TO
  python -m freefood.send_digest --dry-run  # print instead of sending

Environment:
  GMAIL_ADDRESS, GMAIL_APP_PASSWORD  sender (see mailer.py)
  DIGEST_TO      comma-separated recipients (phase 2: just Oliver)
  DIGEST_DAYS    days to cover, default 2 (today and tomorrow)
  SCHEDULE       the cron line that started the run, set by GitHub Actions
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone

from .digest import CENTRAL, render_html, render_text, split
from .finder import find_free_food
from . import mailer

log = logging.getLogger("send_digest")


def right_cron_for_today(schedule: str | None, now: datetime) -> bool:
    """GitHub cron runs in UTC, so the workflow fires at 12:00 and 13:00 UTC.

    7 AM Central is 12:00 UTC in daylight time and 13:00 UTC in standard
    time. Only the run that matches today's offset sends.
    """
    if not schedule:  # started by hand
        return True
    utc_hour = int(schedule.split()[1])
    offset_hours = -int(now.astimezone(CENTRAL).utcoffset().total_seconds() // 3600)
    return utc_hour == 7 + offset_hours


def subject_for(events, now: datetime) -> str:
    sure, _ = split(events)
    today = now.astimezone(CENTRAL).date()
    today_count = sum(1 for f in sure if f.event.starts_at.astimezone(CENTRAL).date() == today)
    day = f"{now.astimezone(CENTRAL):%a %b} {today.day}"
    if today_count:
        return f"Free food today: {today_count} event{'s' if today_count != 1 else ''} ({day})"
    return f"Free food coming up: {len(sure)} events ({day})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    now = datetime.now(timezone.utc)
    if not right_cron_for_today(os.environ.get("SCHEDULE"), now):
        log.info("Not 7 AM Central for this cron slot; skipping.")
        return 0

    days = int(os.environ.get("DIGEST_DAYS") or 2)
    events = find_free_food(days=days, now=now)
    sure, _ = split(events)
    if not sure:
        log.info("No free food found; no email today.")
        return 0

    subject = subject_for(events, now)
    text, html = render_text(events), render_html(events, days=days)
    if args.dry_run:
        print(subject, "\n", text, sep="")
        return 0

    recipients = [r.strip() for r in os.environ.get("DIGEST_TO", "").split(",") if r.strip()]
    if not recipients:
        log.error("DIGEST_TO is empty")
        return 1
    sender = os.environ.get("GMAIL_ADDRESS", "").strip()
    messages = [mailer.build_message(sender=sender, to=r, subject=subject, text=text, html=html) for r in recipients]
    mailer.send(messages)
    log.info("Sent %d email(s) with %d events", len(messages), len(sure))
    return 0


if __name__ == "__main__":
    sys.exit(main())
