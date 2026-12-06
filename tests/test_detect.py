"""Detector cases. Most are taken from real AnchorLink events (Dec 2026)."""

from datetime import datetime, timezone

import pytest

from freefood.detect import detect
from freefood.models import Event


def ev(title, description="", perks=()):
    return Event(
        source="test", source_id=title, title=title,
        starts_at=datetime(2026, 12, 7, 18, tzinfo=timezone.utc), ends_at=None,
        location="", organization="", description=description, url="", perks=list(perks),
    )


def test_perk_is_confirmed_even_without_food_words():
    m = detect(ev("De-stress for Finals: Squishies and Crafts", perks=["Free Food", "Free Stuff"]))
    assert m.confidence == "confirmed"


@pytest.mark.parametrize("title,description", [
    ("Built From Zero: A pitch night", "Please register with your Vanderbilt email. Pizza will be provided"),
    ("Vandy Wesley Dinner and Discussion", "Join us for free food and faith discussion!"),
    ("Peabody Council Thrift", "Refresh your wardrobe and enjoy Chick-fil-A."),
    ("Chanukah on Commons!", "Join us to light your own menorah and enjoy Chanukah treats!"),
    ("Games & Bites", "Enjoy delicious Asian fusion food, unwind with friends."),
    ("GEF Fellows Meet-Up", "Meet up with other GEF Fellows over good food!"),
    ("Midnight Breakfast", "Join the Vanderbilt NPHC at the NPHC House!"),
    ("Donuts and Destress", "Coloring books for Zeppos 2"),
    ("Eat your way through the Holiday with Hillel", "Come to Hillel for all the fun."),
    ("Wingstop and Games", "Come cheer and hang out with your neighbors."),
    ("Lab talk", "Lunch is served at noon."),
])
def test_likely(title, description):
    m = detect(ev(title, description))
    assert m is not None and m.confidence == "likely", m


@pytest.mark.parametrize("title,description", [
    ("Food for Thought Thursdays", "Interested in learning more about Anthropology?"),
    ("Commons Cup: Reuse Pass", "ReusePass is Dining's reusable food container program."),
    ("The Exhale", "All students are welcome. Feel free to bring your dinner."),
    ("SPED GSA Brown Bag Series", "A weekly seminar series with lunch."),
    ("Winter Bake Sale", "Cookies and brownies for a good cause."),
    ("Spring Gala", "Tickets include dinner and dancing."),
    ("Taco night fundraiser", "Tacos are $5 each."),
    ("Yoga Night in the Gallery", "Take a breather from your busy schedule."),
    ("Ceramics Club Weekly Meeting", "Come have fun and be creative with air dry clay!"),
    ("Safer Choices Meeting", "For anyone rethinking their relationship to alcohol, food, or gaming."),
])
def test_not_food(title, description):
    assert detect(ev(title, description)) is None


def test_maybe_for_bare_food_word():
    m = detect(ev("Portuguese Conversation Hour", "Practice your Portuguese with coffee and snacks."))
    assert m.confidence == "maybe"
    assert "coffee" in m.evidence


def test_evidence_is_the_matching_sentence():
    m = detect(ev("Pitch night", "Register first. Pizza will be provided. Doors at 6."))
    assert m.evidence == "Pizza will be provided."
