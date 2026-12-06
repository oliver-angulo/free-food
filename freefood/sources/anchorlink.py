"""AnchorLink (Campus Labs Engage) events.

Uses the same public JSON endpoint the AnchorLink events page calls in the
browser. No login, no HTML scraping. We page through results politely:
one request at a time with a pause between them.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Iterator

import requests

from ..models import Event
from ..text import clean, html_to_text

BASE_URL = "https://anchorlink.vanderbilt.edu"
SEARCH_URL = f"{BASE_URL}/api/discovery/event/search"
USER_AGENT = "VandyFreeFood/0.1 (student project; daily digest of free food events)"
PAGE_SIZE = 100
PAUSE_SECONDS = 1.0
MAX_PAGES = 20  # hard stop: 2,000 events is far more than a week holds


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_event(item: dict) -> Event:
    """Turn one item of the API's `value` list into an Event."""
    org = clean(item.get("organizationName"))
    co_hosts = [clean(n) for n in item.get("organizationNames") or [] if n and clean(n) != org]
    if co_hosts:
        org = " & ".join([org, *co_hosts]) if org else " & ".join(co_hosts)
    return Event(
        source="anchorlink",
        source_id=str(item["id"]),
        title=clean(item.get("name")),
        starts_at=_parse_time(item.get("startsOn")),
        ends_at=_parse_time(item.get("endsOn")),
        location=clean(item.get("location")),
        organization=org.strip(),
        description=html_to_text(item.get("description")),
        url=f"{BASE_URL}/event/{item['id']}",
        perks=list(item.get("benefitNames") or []),
    )


def _search(session: requests.Session, params: dict) -> Iterator[dict]:
    skip = 0
    for page in range(MAX_PAGES):
        if page:
            time.sleep(PAUSE_SECONDS)
        resp = session.get(SEARCH_URL, params={**params, "take": PAGE_SIZE, "skip": skip}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("value") or []
        yield from items
        skip += len(items)
        total = data.get("@odata.count") or 0
        if not items or skip >= total:
            return


def fetch_events(
    days: int = 7,
    *,
    free_food_only: bool = False,
    now: datetime | None = None,
    session: requests.Session | None = None,
) -> list[Event]:
    """Approved events that end after `now` and start before `now + days`.

    free_food_only=True asks AnchorLink for just the events with the Free Food
    perk. With False we get every event, so the keyword detector can catch
    events whose hosts forgot to tick the perk.
    """
    now = now or datetime.now(timezone.utc)
    horizon = now + timedelta(days=days)
    params = {
        "endsAfter": now.isoformat(timespec="seconds"),
        "startsBefore": horizon.isoformat(timespec="seconds"),
        "orderByField": "startsOn",
        "orderByDirection": "ascending",
        "status": "Approved",
        "query": "",
    }
    if free_food_only:
        params["benefitNames[0]"] = "FreeFood"

    own_session = session is None
    session = session or requests.Session()
    session.headers.setdefault("User-Agent", USER_AGENT)
    session.headers.setdefault("Accept", "application/json")
    try:
        return [parse_event(item) for item in _search(session, params)]
    finally:
        if own_session:
            session.close()
