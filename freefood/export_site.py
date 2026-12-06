"""Write docs/events.json, which the website reads to show this week's free food."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from .finder import find_free_food

OUT = Path(__file__).resolve().parent.parent / "docs" / "events.json"


def to_json(events, now: datetime) -> dict:
    return {
        "updated": now.isoformat(timespec="seconds"),
        "events": [
            {
                "title": f.event.title,
                "start": f.event.starts_at.isoformat(),
                "end": f.event.ends_at.isoformat() if f.event.ends_at else None,
                "location": f.event.location,
                "organization": f.event.organization,
                "url": f.event.url,
                "confidence": f.match.confidence,
                "reason": f.match.reason,
                "evidence": f.match.evidence if f.match.evidence != f.event.title else "",
            }
            for f in events
        ],
    }


def write(events, now: datetime) -> None:
    if not events:
        logging.warning("No events found; leaving the old site file in place")
        return
    OUT.write_text(json.dumps(to_json(events, now), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    logging.info("Wrote %d events to %s", len(events), OUT)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    now = datetime.now(timezone.utc)
    write(find_free_food(days=7, now=now), now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
