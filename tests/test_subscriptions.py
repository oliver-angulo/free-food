from freefood import send_confirmations, subscribers


class FakeResp:
    def __init__(self, data=None):
        self._data = data or []

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def test_active_queries_postgrest(monkeypatch):
    calls = []
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "eyJk")
    monkeypatch.setattr(subscribers.requests, "get",
                        lambda url, headers, params, timeout: calls.append((url, headers, params)) or FakeResp([{"email": "a@gmail.com", "token": "t1"}]))
    subs = subscribers.active()
    assert subs[0].email == "a@gmail.com"
    url, headers, params = calls[0]
    assert url.endswith("/rest/v1/subscribers")
    assert headers["Authorization"] == "Bearer eyJk" and headers["apikey"] == "eyJk"
    assert params["status"] == "eq.active"
    assert subs[0].unsubscribe_url.endswith("/functions/v1/subs/unsubscribe?token=t1")


def test_confirmations_sent_then_marked(monkeypatch):
    sub = subscribers.Subscriber("a@gmail.com", "t1")
    sent, marked = [], []
    monkeypatch.setattr(subscribers, "awaiting_confirmation_email", lambda: [sub])
    monkeypatch.setattr(subscribers, "mark_confirmation_sent", marked.append)
    monkeypatch.setattr(send_confirmations.mailer, "send", sent.extend)
    monkeypatch.setenv("GMAIL_ADDRESS", "bot@gmail.com")
    assert send_confirmations.main() == 0
    assert sent[0]["To"] == "a@gmail.com"
    assert sub.confirm_url in sent[0].get_body(("plain",)).get_content()
    assert marked == [sub]


def test_claim_digest_day(monkeypatch):
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_x")

    class R:
        def __init__(self, code):
            self.status_code = code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(self.status_code)

    codes = iter([201, 409])
    monkeypatch.setattr(subscribers.requests, "post", lambda url, headers, json, timeout: R(next(codes)))
    assert subscribers.claim_digest_day("2026-12-07") is True
    assert subscribers.claim_digest_day("2026-12-07") is False
