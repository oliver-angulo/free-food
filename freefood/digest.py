"""Render the list of free food events as plain text or HTML."""

from __future__ import annotations

import html
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .models import FoodEvent

CENTRAL = ZoneInfo("America/Chicago")


def _local(dt: datetime) -> datetime:
    return dt.astimezone(CENTRAL)


def _time(dt: datetime) -> str:
    return _local(dt).strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")


def _day(dt: datetime) -> str:
    d = _local(dt)
    return f"{d:%A}, {d:%b} {d.day}"


def _when(f: FoodEvent) -> str:
    e = f.event
    if e.ends_at:
        return f"{_time(e.starts_at)} to {_time(e.ends_at)}"
    return _time(e.starts_at)


def _by_day(events: list[FoodEvent]) -> dict[str, list[FoodEvent]]:
    days: dict[str, list[FoodEvent]] = defaultdict(list)
    for f in events:
        days[_day(f.event.starts_at)].append(f)
    return days


def split(events: list[FoodEvent]) -> tuple[list[FoodEvent], list[FoodEvent]]:
    sure = [f for f in events if f.match.confidence != "maybe"]
    maybe = [f for f in events if f.match.confidence == "maybe"]
    return sure, maybe


def render_text(events: list[FoodEvent]) -> str:
    sure, maybe = split(events)
    if not events:
        return "No free food events found."
    out = [f"{len(sure)} events with free food"]
    for day, items in _by_day(sure).items():
        out.append(f"\n== {day} ==")
        for f in items:
            e = f.event
            out.append(f"* {e.title}")
            out.append(f"  {_when(f)} | {e.location or 'location TBA'}")
            if e.organization:
                out.append(f"  {e.organization}")
            out.append(f"  Why: {f.match.reason}" + (f' ("{f.match.evidence}")' if f.match.evidence and f.match.evidence != e.title else ""))
            out.append(f"  {e.url}")
    if maybe:
        out.append(f"\n-- Might have food ({len(maybe)}) --")
        for f in maybe:
            e = f.event
            out.append(f"* {_day(e.starts_at)}, {_time(e.starts_at)}: {e.title} ({f.match.reason})")
            out.append(f"  {e.url}")
    return "\n".join(out)


def _span(days: int) -> str:
    if days == 1:
        return "today"
    if days == 2:
        return "today and tomorrow"
    return "in the next week" if days == 7 else f"in the next {days} days"


def render_html(events: list[FoodEvent], *, unsubscribe_url: str | None = None, days: int = 7,
                site_url: str | None = None) -> str:
    esc = html.escape
    sure, maybe = split(events)
    parts = [
        '<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:620px;margin:auto;color:#1a1a1a">',
        f'<h2 style="margin-bottom:4px">Free food at Vanderbilt</h2>',
        f'<p style="color:#555;margin-top:0">{len(sure)} events {_span(days)}</p>',
    ]
    for day, items in _by_day(sure).items():
        parts.append(f'<h3 style="border-bottom:1px solid #ddd;padding-bottom:4px">{esc(day)}</h3>')
        for f in items:
            e = f.event
            quote = f.match.evidence if f.match.evidence and f.match.evidence != e.title else ""
            parts.append(
                '<div style="margin:0 0 14px">'
                f'<a href="{esc(e.url)}" style="font-weight:600;color:#1a1a1a">{esc(e.title)}</a><br>'
                f'<span style="color:#555">{esc(_when(f))} · {esc(e.location or "Location TBA")}</span><br>'
                + (f'<span style="color:#555">{esc(e.organization)}</span><br>' if e.organization else "")
                + (f'<span style="color:#777;font-style:italic">“{esc(quote)}”</span>' if quote else f'<span style="color:#777">{esc(f.match.reason)}</span>')
                + "</div>"
            )
    if maybe:
        parts.append('<h3 style="color:#555">Might have food</h3><ul style="color:#555">')
        for f in maybe:
            e = f.event
            parts.append(f'<li>{esc(_day(e.starts_at))}, {esc(_time(e.starts_at))}: <a href="{esc(e.url)}">{esc(e.title)}</a> ({esc(f.match.reason)})</li>')
        parts.append("</ul>")
    parts.append('<p style="color:#888;font-size:12px;margin-top:28px">A student project, not an official Vanderbilt service. Food can run out, so go early.')
    if site_url:
        parts.append(f' <a href="{esc(site_url)}" style="color:#888">See the full week</a>.')
    if unsubscribe_url:
        parts.append(f' <a href="{esc(unsubscribe_url)}" style="color:#888">Unsubscribe</a>')
    parts.append("</p></div>")
    return "".join(parts)
