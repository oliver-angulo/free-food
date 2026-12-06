"""Decide whether an event has free food.

Three levels:
  confirmed  the source itself says so (AnchorLink's "Free Food" perk)
  likely     a strong phrase like "free pizza" or "lunch will be provided"
  maybe      a food word with no "free"/"provided" around it ("good food, great music")

A negative phrase (bake sale, tickets, a price) cancels keyword matches,
but never the source's own perk tag.
"""

from __future__ import annotations

import re

from .models import Event, FoodMatch

FOOD_PERKS = {"free food"}

FOOD_WORDS = (
    r"food|pizza|wingstop|chipotle|crumbl|latkes|lunch|dinner|breakfast|brunch|snacks?|refreshments|treats|"
    r"boba|bubble tea|coffee|donuts?|doughnuts?|cookies?|cupcakes|cake|bagels|"
    r"tacos|burritos|wings|bbq|barbecue|ice cream|popcorn|candy|chick-fil-a|"
    r"insomnia cookies|catering|catered|hot chocolate|cider|sandwiches|subs|"
    r"meal|drinks|beverages|desserts?|pastries|smoothies"
)

STRONG_PATTERNS = [
    # "free pizza", "free food and drinks"
    rf"\bfree\s+(?:\w+\s+){{0,2}}(?:{FOOD_WORDS})\b",
    # "pizza will be provided", "lunch is served", "refreshments provided"
    rf"\b(?:{FOOD_WORDS})\b[^.!?\n]{{0,40}}\b(?:will be|is|are|being)?\s*(?:provided|served|available|included|on us)\b",
    # "we'll provide lunch", "serving dinner"
    rf"\b(?:provid\w*|serv(?:e|ing)|offer\w*|feed(?:ing)? you)\s+(?:\w+\s+){{0,3}}(?:{FOOD_WORDS})\b",
    # "catered by", "catered lunch"
    r"\bcatered\b",
    # "enjoy Chick-fil-A", "enjoy delicious Asian fusion food"
    rf"\benjoy\s+(?:\w+\s+){{0,3}}(?:{FOOD_WORDS})\b",
    # "over good food", "delicious food, festive treats"
    rf"\b(?:good|great|delicious|yummy|tasty|amazing|plenty of)\s+(?:{FOOD_WORDS})\b",
    r"\b(?:come hungry|grab a bite|eat your way)\b",
    r"\bcomplimentary\s+(?:\w+\s+){0,2}(?:" + FOOD_WORDS + r")\b",
]

# A bare "food" is too vague on its own ("food systems", "food, gaming, ...").
WEAK_WORDS = FOOD_WORDS.replace("food|", "", 1)
WEAK_PATTERN = rf"\b(?:{WEAK_WORDS})\b"
# A food word in the event's own title ("Midnight Breakfast", "Donuts and Destress")
TITLE_PATTERN = rf"\b(?:{WEAK_WORDS}|bites|eat)\b"

NEGATIVE_PATTERNS = [
    r"\bbake sale\b",
    r"\bfundrais\w*\b",
    r"\bfor sale\b",
    r"\bfor purchase\b",
    r"\bavailable to purchase\b",
    r"\bbuy (?:a |your )?(?:ticket|food|plate)s?\b",
    r"\btickets?\b",
    r"\$\s?\d",
    r"\bpotluck\b",
    r"\bbring (?:your own|your|a)?\s*(?:dish|food|snacks|lunch|dinner|breakfast)\b",
    r"\bbrown bag\b",
    r"\bfood for thought\b",
    r"\bfood container",
    r"\bbyo\w?\b",
    r"\bfood (?:drive|insecurity|justice|systems|pantry drive)\b",
]

_STRONG = [re.compile(p, re.IGNORECASE) for p in STRONG_PATTERNS]
_WEAK = re.compile(WEAK_PATTERN, re.IGNORECASE)
_TITLE = re.compile(TITLE_PATTERN, re.IGNORECASE)
_NEGATIVE = [re.compile(p, re.IGNORECASE) for p in NEGATIVE_PATTERNS]
_SENTENCE_END = re.compile(r"[.!?\n]")


def _sentence_around(text: str, start: int, end: int, limit: int = 160) -> str:
    """The sentence containing text[start:end], trimmed to `limit` chars."""
    left = max((m.end() for m in _SENTENCE_END.finditer(text, 0, start)), default=0)
    right_match = _SENTENCE_END.search(text, end)
    right = right_match.end() if right_match else len(text)
    sentence = text[left:right].strip()
    if len(sentence) > limit:
        # center the window on the match
        mid = (start + end) // 2 - left
        lo = max(0, mid - limit // 2)
        sentence = ("…" if lo else "") + sentence[lo : lo + limit].strip() + "…"
    return sentence


def detect(event: Event) -> FoodMatch | None:
    """Return a FoodMatch if the event looks like it has free food, else None."""
    perks = {p.strip().lower() for p in event.perks}
    if perks & FOOD_PERKS:
        return FoodMatch(confidence="confirmed", reason="Free Food perk on AnchorLink")

    text = f"{event.title}\n{event.description}"

    if any(neg.search(text) for neg in _NEGATIVE):
        return None

    for pattern in _STRONG:
        m = pattern.search(text)
        if m:
            return FoodMatch(
                confidence="likely",
                reason=f'mentions "{m.group(0).strip()}"',
                evidence=_sentence_around(text, m.start(), m.end()),
            )

    m = _TITLE.search(event.title)
    if m:
        return FoodMatch(
            confidence="likely",
            reason=f'"{m.group(0)}" in the event name',
            evidence=event.title,
        )

    m = _WEAK.search(text)
    if m:
        return FoodMatch(
            confidence="maybe",
            reason=f'mentions "{m.group(0)}"',
            evidence=_sentence_around(text, m.start(), m.end()),
        )
    return None
