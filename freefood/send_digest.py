"""Daily job: find free food and email it.

  python -m freefood.send_digest            # send to DIGEST_TO
  python -m freefood.send_digest --dry-run  # print instead of sending

Environment:
  GMAIL_ADDRESS, GMAIL_APP_PASSWORD  sender (see mailer.py)
  DIGEST_TO      comma-separated owner recipients (always get the email)
  SUPABASE_SERVICE_ROLE_KEY  reads confirmed subscribers
  DIGEST_DAYS    days to cover, default 2 (today and tomorrow)
  SCHEDULE       the cron line that started the run, set by GitHub Actions
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timedelta, timezone

from .digest import CENTRAL, render_html, render_text, split
from .finder import find_free_food
from . import export_site, mailer, subscribers

SITE_URL = "https://oliver-angulo.github.io/free-food/"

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

    # One AnchorLink pull a day: a week of events for the website,
    # and the first `days` of it for the email.
    week = find_free_food(days=7, now=now)
    if not args.dry_run:
        export_site.write(week, now)
    days = int(os.environ.get("DIGEST_DAYS") or 2)
    events = [f for f in week if f.event.starts_at < now + timedelta(days=days)]
    sure, _ = split(events)
    if not sure:
        log.info("No free food found; no email today.")
        return 0

    subject = subject_for(events, now)
    text, html = render_text(events), render_html(events, days=days)
    if args.dry_run:
        print(subject, "\n", text, sep="")
        return 0

    owners = [r.strip() for r in os.environ.get("DIGEST_TO", "").split(",") if r.strip()]
    subs = subscribers.active() if os.environ.get("SUPABASE_SERVICE_ROLE_KEY") else []
    sender = mailer.sender_address()
    messages, seen = [], set()
    for addr in owners:
        if addr.lower() not in seen:
            seen.add(addr.lower())
            messages.append(mailer.build_message(sender=sender, to=addr, subject=subject, text=text,
                                                 html=render_html(events, days=days, site_url=SITE_URL)))
    for sub in subs:
        if sub.email.lower() in seen:
            continue
        seen.add(sub.email.lower())
        sub_text = f"{text}\n\nUnsubscribe: {sub.unsubscribe_url}"
        sub_html = render_html(events, days=days, unsubscribe_url=sub.unsubscribe_url, site_url=SITE_URL)
        messages.append(mailer.build_message(sender=sender, to=sub.email, subject=subject, text=sub_text,
                                             html=sub_html, unsubscribe_url=sub.unsubscribe_url))
    if not messages:
        log.error("No recipients: set DIGEST_TO or add subscribers")
        return 1
    mailer.send(messages)
    log.info("Sent %d email(s) (%d subscribers) with %d events", len(messages), len(subs), len(sure))
    return 0

if __name__ == "__main__":
    sys.exit(main())
