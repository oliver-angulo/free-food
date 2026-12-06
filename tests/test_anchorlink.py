import json
from datetime import datetime, timezone
from pathlib import Path

from freefood.finder import select_food_events
from freefood.sources import anchorlink

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "anchorlink_page.json").read_text())


def test_parse_event():
    e = anchorlink.parse_event(FIXTURE["value"][2])
    assert e.key == "anchorlink:13011921"
    assert e.url == "https://anchorlink.vanderbilt.edu/event/13011921"
    assert e.starts_at == datetime(2026, 12, 7, 22, 30, tzinfo=timezone.utc)
    assert e.perks == ["Free Food"]
    assert "Revitalizing & Empowering" in e.organization  # co-host included, unescaped
    assert "<p>" not in e.description and "good food" in e.description


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


class FakeSession:
    """Serves the fixture one event per page to exercise paging."""

    def __init__(self):
        self.headers = {}
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append(params)
        skip = params["skip"]
        return FakeResponse({"@odata.count": 3, "value": FIXTURE["value"][skip:skip + 1]})


def test_fetch_pages_until_count(monkeypatch):
    monkeypatch.setattr(anchorlink, "PAGE_SIZE", 1)
    monkeypatch.setattr(anchorlink, "PAUSE_SECONDS", 0)
    session = FakeSession()
    events = anchorlink.fetch_events(days=7, now=datetime(2026, 12, 6, tzinfo=timezone.utc), session=session)
    assert [e.source_id for e in events] == ["12977008", "13017139", "13011921"]
    assert [c["skip"] for c in session.calls] == [0, 1, 2]
    assert session.calls[0]["status"] == "Approved"
    assert session.calls[0]["startsBefore"].startswith("2026-12-13")
    assert session.headers["User-Agent"].startswith("VandyFreeFood")


def test_free_food_only_adds_perk_filter():
    session = FakeSession()
    anchorlink.fetch_events(free_food_only=True, session=session, now=datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert session.calls[0]["benefitNames[0]"] == "FreeFood"


def test_select_sorts_and_dedupes():
    events = [anchorlink.parse_event(i) for i in FIXTURE["value"]]
    found = select_food_events(events + events[:1])
    assert [f.event.source_id for f in found] == ["12977008", "13011921", "13017139"]
    assert [f.match.confidence for f in found] == ["confirmed", "confirmed", "likely"]
