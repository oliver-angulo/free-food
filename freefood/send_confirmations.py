"""Email a confirm link to everyone who just signed up (runs every few minutes)."""

from __future__ import annotations

import html
import logging
import sys

from . import mailer, subscribers

log = logging.getLogger("send_confirmations")

SUBJECT = "Confirm your Vanderbilt Free Food signup"


def confirmation_message(sender: str, sub: subscribers.Subscriber):
    text = (
        "Someone (hopefully you) signed up for the Vanderbilt Free Food daily email.\n\n"
        f"Confirm here: {sub.confirm_url}\n\n"
        "If this wasn't you, ignore this email and you won't hear from us again."
    )
    link = html.escape(sub.confirm_url)
    body = (
        '<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:520px;margin:auto">'
        "<p>Someone (hopefully you) signed up for the <b>Vanderbilt Free Food</b> daily email.</p>"
        f'<p><a href="{link}" style="background:#1a1a1a;color:#fff;padding:10px 16px;border-radius:6px;'
        'text-decoration:none;display:inline-block">Confirm my signup</a></p>'
        '<p style="color:#777;font-size:13px">If this wasn\'t you, ignore this email and you won\'t hear from us again.</p></div>'
    )
    return mailer.build_message(sender=sender, to=sub.email, subject=SUBJECT, text=text, html=body)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    pending = subscribers.awaiting_confirmation_email()
    if not pending:
        log.info("No new signups.")
        return 0
    sender = mailer.sender_address()
    messages = [confirmation_message(sender, s) for s in pending]
    mailer.send(messages)
    for s in pending:
        subscribers.mark_confirmation_sent(s)
    log.info("Sent %d confirmation email(s)", len(pending))
    return 0


if __name__ == "__main__":
    sys.exit(main())
