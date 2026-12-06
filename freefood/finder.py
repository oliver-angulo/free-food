"""Run every source, detect free food, and return a clean, sorted list."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from .detect import detect
from .models import Event, FoodEvent
from .sources import anchorlink

log = logging.getLogger(__name__)

# Events that run for days (semester-long contests, weekly office hours
# entered as one block) are noise in a daily digest.
MAX_EVENT_LENGTH = timedelta(hours=36)

CONFIDENCE_ORDER = {"confirmed": 0, "likely": 1, "maybe": 2}


def _too_long(event: Event) -> bool:
    return bool(event.ends_at and event.ends_at - event.starts_at > MAX_EVENT_LENGTH)


def find_free_food(days: int = 7, *, include_maybe: bool = True, now: datetime | None = None) -> list[FoodEvent]:
    now = now or datetime.now(timezone.utc)
    events: list[Event] = []
    try:
        events += anchorlink.fetch_events(days=days, now=now)
    except Exception:  # one broken source should not kill the digest
        log.exception("AnchorLink fetch failed")
    return select_food_events(events, include_maybe=include_maybe)


def select_food_events(events: list[Event], *, include_maybe: bool = True) -> list[FoodEvent]:
    seen: set[str] = set()
    found: list[FoodEvent] = []
    for event in events:
        if event.key in seen or _too_long(event):
            continue
        seen.add(event.key)
        match = detect(event)
        if match is None or (match.confidence == "maybe" and not include_maybe):
            continue
        found.append(FoodEvent(event, match))
    found.sort(key=lambda f: (f.event.starts_at, CONFIDENCE_ORDER[f.match.confidence]))
    return found
