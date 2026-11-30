"""Running for real users: the health check, plain errors, and request size."""
import init


def test_health_needs_no_sign_in_and_checks_the_database(api, monkeypatch):
    assert api.get("/health")[0] == 200     # no token
    import backend

    def down(*a, **k):
        raise RuntimeError("no database")

    monkeypatch.setattr(backend.db, "command", down)
    status, body = api.get("/health")
    assert status == 503 and body == {"ok": False}


def test_other_routes_still_need_a_sign_in(api):
    assert api.get("/dev/posts")[0] == 401


def test_unexpected_errors_are_logged_but_never_sent_to_the_app(api, user, monkeypatch, caplog):
    user("alice")
    import routes.dev.posts.route as route

    def boom(*a, **k):
        raise RuntimeError("secret internal detail: /srv/app/db.py line 12")

    monkeypatch.setattr(route, "my_posts_for", boom)
    status, body = api.get("/dev/posts", as_="alice")
    assert status == 500
    assert "secret" not in str(body) and body["error"].startswith("Something went wrong")
    assert "secret internal detail" in caplog.text   # but the server log has it


def test_routes_with_their_own_catch_all_send_the_plain_message_too(api, user, monkeypatch):
    user("alice")
    import routes.dev.locations.route as route

    def boom(*a, **k):
        raise RuntimeError("secret")

    monkeypatch.setattr(route, "current_user", boom)
    status, body = api.get("/dev/locations", as_="alice")
    assert status == 500 and "secret" not in str(body)


def test_oversized_requests_are_refused_before_the_sign_in_check(api, user):
    user("alice")
    big = {"note": "x" * (2 * 1024 * 1024)}
    assert api.post("/dev/report", as_="alice", json=big) == (413, {"error": "That request is too big"})
    assert api.post("/dev/report", json=big)[0] == 413   # no token: still 413, not 401
    assert init.app.config["MAX_CONTENT_LENGTH"] == 1024 * 1024
