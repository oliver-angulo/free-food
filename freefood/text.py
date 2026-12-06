"""Small text helpers."""

from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")
_BLOCK_TAG = re.compile(r"</?(p|br|div|li|h[1-6])\b[^>]*>", re.IGNORECASE)
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")
_SPACE = re.compile(r"[ \t\r\f\v]+")


def html_to_text(raw: str | None) -> str:
    """Turn an HTML description into readable plain text."""
    if not raw:
        return ""
    text = _BLOCK_TAG.sub("\n", raw)
    text = _TAG.sub("", text)
    text = html.unescape(text).replace("\xa0", " ")
    text = _INVISIBLE.sub("", text)
    lines = [_SPACE.sub(" ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def clean(value: str | None) -> str:
    """Unescape and trim a short plain field (title, org, location)."""
    return _INVISIBLE.sub("", html.unescape(value or "")).strip()
