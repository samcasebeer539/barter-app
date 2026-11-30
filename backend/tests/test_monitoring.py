"""Error reporting (monitoring.py): unexpected errors reach Sentry, and
what's sent stays private (no bodies, tokens, cookies or IP addresses)."""
import json

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport

import monitoring


class Captured(Transport):
    """Collects what would be sent to Sentry instead of sending it."""
    events = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "event":
                Captured.events.append(json.loads(item.payload.get_bytes()))


@pytest.fixture
def sentry(monkeypatch):
    Captured.events = []
    monkeypatch.setenv("SENTRY_DSN", "https://public@sentry.example/1")
    real_init = sentry_sdk.init
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: real_init(transport=Captured, **kw))
    assert monitoring.init_monitoring()
    yield Captured.events
    sentry_sdk.get_client().close()
    monkeypatch.delenv("SENTRY_DSN")  # first: init() with no dsn reads it
    real_init()  # back to off


def test_off_without_a_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    assert monitoring.init_monitoring() is False


def test_an_unexpected_error_is_reported_privately(api, user, monkeypatch, sentry):
    user("alice")
    import routes.dev.safety.route as route

    def boom(*a, **k):
        raise RuntimeError("the database said no")

    monkeypatch.setattr(route, "current_user", boom)
    # Built in pieces so it's on no source line (Sentry includes a few lines
    # of code around each frame; this checks what was sent, not the code).
    secret = " ".join(["my", "phone", "number", "is", "555" + "-0100"])
    status = api.client.post(
        "/dev/report",
        json={"note": secret},
        headers={"Authorization": "Bearer alice", "Cookie": "session=abc", "CF-Connecting-IP": "203.0.113.9"},
    ).status_code
    assert status == 500
    sentry_sdk.flush()
    assert len(sentry) == 1
    event = sentry[0]
    sent = json.dumps(event)
    assert event["exception"]["values"][-1]["value"] == "the database said no"
    assert event["user"] == {"id": "alice"}            # the account id only
    assert "Bearer alice" not in sent                  # no sign-in token
    assert secret not in sent                          # no request body
    assert "session=abc" not in sent                   # no cookies
    assert "203.0.113.9" not in sent                   # no IP address
    assert event["request"]["method"] == "POST" and event["request"]["url"].endswith("/dev/report")


def test_errors_answered_by_a_routes_own_handler_are_reported_too(api, user, monkeypatch, sentry):
    user("alice")
    import routes.dev.locations.route as route

    def boom(*a, **k):
        raise RuntimeError("locations broke")

    monkeypatch.setattr(route, "current_user", boom)
    assert api.get("/dev/locations", as_="alice")[0] == 500
    sentry_sdk.flush()
    assert [e["exception"]["values"][-1]["value"] for e in sentry] == ["locations broke"]


def test_ordinary_refusals_arent_reported(api, user, sentry):
    user("alice")
    assert api.get("/dev/posts")[0] == 401                       # not signed in
    assert api.get("/dev/feed/nope", as_="alice")[0] == 400      # bad id
    assert api.post("/dev/posts", as_="alice", json={"photos": "x"})[0] == 400
    sentry_sdk.flush()
    assert sentry == []


def test_access_log_lines_never_ride_along(api, user, monkeypatch, sentry):
    # gunicorn logs every request (with the visitor's IP) at INFO; only
    # warnings and errors may be attached to an error.
    import logging
    user("alice")
    ip = ".".join(["203", "0", "113", "7"])
    import routes.dev.locations.route as route

    def boom(*a, **k):
        # Both logged during the request (breadcrumbs belong to a request).
        logging.getLogger("gunicorn.access").info(f'{ip} - - "GET /dev/feed HTTP/1.1" 200')
        logging.getLogger("win-win").warning("storage was slow")
        raise RuntimeError("x")

    monkeypatch.setattr(route, "current_user", boom)
    api.get("/dev/locations", as_="alice")
    sentry_sdk.flush()
    crumbs = [c.get("message", "") for c in (sentry[0].get("breadcrumbs") or {}).get("values", [])]
    assert "storage was slow" in crumbs          # warnings do come along
    assert not any(ip in c for c in crumbs)      # access log lines don't
