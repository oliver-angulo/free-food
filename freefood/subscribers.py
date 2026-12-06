"""Read and update the subscriber list in Supabase (PostgREST API).

Needs SUPABASE_SERVICE_ROLE_KEY (GitHub Actions secret). The project URL
is public, so it lives here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://houmttwvilneyehwljmh.supabase.co")
FUNCTIONS_URL = f"{SUPABASE_URL}/functions/v1/subs"


@dataclass
class Subscriber:
    email: str
    token: str

    @property
    def unsubscribe_url(self) -> str:
        return f"{FUNCTIONS_URL}/unsubscribe?token={self.token}"

    @property
    def confirm_url(self) -> str:
        return f"{FUNCTIONS_URL}/confirm?token={self.token}"


def _headers() -> dict:
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip()
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):  # legacy JWT service_role key also goes in Authorization
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _get(params: dict) -> list[Subscriber]:
    resp = requests.get(f"{SUPABASE_URL}/rest/v1/subscribers", headers=_headers(),
                        params={"select": "email,token", **params}, timeout=30)
    resp.raise_for_status()
    return [Subscriber(r["email"], r["token"]) for r in resp.json()]


def active() -> list[Subscriber]:
    return _get({"status": "eq.active", "order": "created_at"})


def awaiting_confirmation_email() -> list[Subscriber]:
    return _get({"status": "eq.pending", "confirm_sent_at": "is.null", "order": "created_at"})


def mark_confirmation_sent(sub: Subscriber) -> None:
    resp = requests.patch(f"{SUPABASE_URL}/rest/v1/subscribers", headers=_headers(),
                          params={"token": f"eq.{sub.token}"},
                          json={"confirm_sent_at": datetime.now(timezone.utc).isoformat()}, timeout=30)
    resp.raise_for_status()


def claim_digest_day(day: str) -> bool:
    """Record that today's digest is going out. False if it already went out."""
    resp = requests.post(f"{SUPABASE_URL}/rest/v1/digest_runs", headers=_headers(), json={"day": day}, timeout=30)
    if resp.status_code == 409:
        return False
    resp.raise_for_status()
    return True


def release_digest_day(day: str) -> None:
    """Undo a claim after a failed send so a retry can go out."""
    requests.delete(f"{SUPABASE_URL}/rest/v1/digest_runs", headers=_headers(), params={"day": f"eq.{day}"}, timeout=30)
