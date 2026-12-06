"""Send the digest through Gmail SMTP.

Needs two environment variables (GitHub Actions secrets):
  GMAIL_ADDRESS       the sending account, e.g. vandyfreefood@gmail.com
  GMAIL_APP_PASSWORD  a Google app password for that account
"""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
SENDER_NAME = "Vanderbilt Free Food"


def build_message(*, sender: str, to: str, subject: str, text: str, html: str,
                  unsubscribe_url: str | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((SENDER_NAME, sender))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=sender.split("@")[-1])
    if unsubscribe_url:
        msg["List-Unsubscribe"] = f"<{unsubscribe_url}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    return msg


def sender_address() -> str:
    sender = os.environ.get("GMAIL_ADDRESS", "").strip()
    if "@" not in sender:
        raise SystemExit("GMAIL_ADDRESS secret is missing or not an email address")
    return sender


def send(messages: list[EmailMessage]) -> None:
    sender = sender_address()
    # Google shows app passwords as "abcd efgh ijkl mnop"; the spaces are not part of it.
    password = "".join(os.environ.get("GMAIL_APP_PASSWORD", "").split())
    if len(password) != 16:
        raise SystemExit(f"GMAIL_APP_PASSWORD should be 16 letters, got {len(password)}; make a new app password")
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
        smtp.login(sender, password)
        for msg in messages:
            smtp.send_message(msg)
