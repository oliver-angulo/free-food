"""Shared data shapes used by every source."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Event:
    """One event from any source, normalized to a common shape."""

    source: str  # e.g. "anchorlink"
    source_id: str  # the event's id within its source
    title: str
    starts_at: datetime  # timezone-aware
    ends_at: datetime | None
    location: str
    organization: str
    description: str  # plain text, HTML stripped
    url: str
    perks: list[str] = field(default_factory=list)  # e.g. ["Free Food", "Free Stuff"]

    @property
    def key(self) -> str:
        """Stable id across runs, used to dedupe."""
        return f"{self.source}:{self.source_id}"


@dataclass
class FoodMatch:
    """Result of running the detector on one event."""

    confidence: str  # "confirmed" | "likely" | "maybe"
    reason: str  # short human explanation, e.g. "Free Food perk on AnchorLink"
    evidence: str = ""  # the sentence that triggered a keyword match, if any


@dataclass
class FoodEvent:
    event: Event
    match: FoodMatch
