from datetime import datetime, timezone

from freefood.mailer import build_message
from freefood.send_digest import right_cron_for_today


def test_cron_slot_standard_time():
    winter = datetime(2026, 12, 7, 13, 5, tzinfo=timezone.utc)  # CST, UTC-6
    assert right_cron_for_today("0 13 * * *", winter)
    assert not right_cron_for_today("0 12 * * *", winter)


def test_cron_slot_daylight_time():
    summer = datetime(2026, 9, 7, 12, 5, tzinfo=timezone.utc)  # CDT, UTC-5
    assert right_cron_for_today("0 12 * * *", summer)
    assert not right_cron_for_today("0 13 * * *", summer)


def test_manual_run_always_sends():
    assert right_cron_for_today(None, datetime.now(timezone.utc))
    assert right_cron_for_today("", datetime.now(timezone.utc))


def test_message_has_text_html_and_unsubscribe():
    msg = build_message(sender="a@gmail.com", to="b@gmail.com", subject="s", text="hi", html="<p>hi</p>",
                        unsubscribe_url="https://example.com/u?t=1")
    assert msg["From"] == "Vanderbilt Free Food <a@gmail.com>"
    assert msg["List-Unsubscribe"] == "<https://example.com/u?t=1>"
    assert [p.get_content_type() for p in msg.iter_parts()] == ["text/plain", "text/html"]


def test_dry_run_renders(monkeypatch, capsys):
    import json
    from pathlib import Path
    from freefood import send_digest
    from freefood.finder import select_food_events
    from freefood.sources.anchorlink import parse_event

    items = json.loads((Path(__file__).parent / "fixtures" / "anchorlink_page.json").read_text())["value"]
    found = select_food_events([parse_event(i) for i in items])
    monkeypatch.setattr(send_digest, "find_free_food", lambda days, now: found if days == 7 else [])
    monkeypatch.delenv("SCHEDULE", raising=False)
    monkeypatch.setenv("DIGEST_DAYS", "100000")  # fixture dates are fixed; include them all
    assert send_digest.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Built From Zero" in out
