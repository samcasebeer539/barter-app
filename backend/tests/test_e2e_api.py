"""The test-only API the end-to-end tests use (routes/e2e/route.py), and
that it can't be reached on a real server."""
import flask
import pytest

import init
from routes.e2e.route import e2e_bp


@pytest.fixture
def e2e(monkeypatch):
    monkeypatch.setenv("E2E_TOKEN", "secret")
    monkeypatch.setenv("MONGO_DB_NAME", "e2e")
    app = flask.Flask("e2e-test")
    app.register_blueprint(e2e_bp)
    client = app.test_client()

    def call(path, json=None, token="secret"):
        r = client.post(path, json=json or {}, headers={"X-E2E-Token": token})
        return r.status_code, r.get_json(silent=True)

    return call


def test_not_on_the_real_server():
    # init.app is built without E2E_TOKEN: the routes don't exist at all.
    assert not [r.rule for r in init.app.url_map.iter_rules() if r.rule.startswith("/e2e")]


def test_off_for_the_prod_database_even_with_a_token(e2e, monkeypatch):
    monkeypatch.setenv("MONGO_DB_NAME", "prod")
    assert e2e("/e2e/partner")[0] == 404


def test_needs_the_token(e2e):
    assert e2e("/e2e/partner", token="wrong")[0] == 401


def test_a_partner_with_posts_shows_in_the_feed(e2e, api, user):
    user("tester")
    status, partner = e2e("/e2e/partner", {"titles": ["E2E Lamp"]})
    assert status == 201 and [p["title"] for p in partner["posts"]] == ["E2E Lamp"]
    _, feed = api.get("/dev/feed", as_="tester")
    assert [p["post_title"] for p in feed] == ["E2E Lamp"]


def test_the_partner_answers_questions_then_everything_is_cleaned_up(e2e, api, user, db):
    user("tester")
    _, partner = e2e("/e2e/partner", {"titles": ["E2E Lamp"]})
    lamp = partner["posts"][0]["id"]
    api.post("/dev/trades/query", as_="tester", json={"targetPostId": lamp, "message": "Works?"})
    api.post("/dev/trades/offer", as_="tester", json={"targetPostId": lamp})
    assert e2e("/e2e/answer", {"partnerId": partner["partnerId"]}) == (200, {"answered": 1})
    _, open_tab = api.get("/dev/trades/open_tab", as_="tester")
    assert open_tab["queries"][0]["messages"][-1]["message"] == "Yes, it works great."

    assert e2e("/e2e/cleanup", {"partnerId": partner["partnerId"]})[0] == 200
    assert db.games_collection.count_documents({}) == 0
    assert db.posts_collection.count_documents({}) == 0
    assert db.user_data_collection.count_documents({"first_name": "Pat"}) == 0


def test_cleanup_removes_a_leftover_test_account_but_never_a_real_one(e2e, api, user, db, monkeypatch):
    import firebase_admin.auth as fb
    deleted = []
    monkeypatch.setattr(fb, "get_user_by_email", lambda email: type("U", (), {"uid": "uid-" + email})(), raising=False)
    monkeypatch.setattr(fb, "delete_user", lambda uid: deleted.append(uid), raising=False)
    tester = user("tester", email="e2e+abc123@example.com")
    real = user("real", email="sam@example.com")
    _, partner = e2e("/e2e/partner")
    assert e2e("/e2e/cleanup", {"partnerId": partner["partnerId"], "testerEmail": "e2e+abc123@example.com"}) == (
        200, {"success": True, "removedTester": True})
    assert db.user_data_collection.find_one({"_id": tester["_id"]}) is None
    assert deleted == ["uid-e2e+abc123@example.com"]
    _, partner = e2e("/e2e/partner")
    assert e2e("/e2e/cleanup", {"partnerId": partner["partnerId"], "testerEmail": "sam@example.com"})[1]["removedTester"] is False
    assert db.user_data_collection.find_one({"_id": real["_id"]}) is not None


def test_the_real_servers_sign_in_check_lets_test_routes_through_only_on_a_test_server(monkeypatch):
    # The app checks every request for a Firebase sign-in first; the test
    # routes have none (they use E2E_TOKEN), so on a test server they must
    # get past it, and everywhere else they mustn't.
    with init.app.test_request_context("/e2e/partner", method="POST"):
        monkeypatch.setenv("E2E_TOKEN", "secret")
        monkeypatch.setenv("MONGO_DB_NAME", "e2e")
        assert init.require_firebase_token() is None
        monkeypatch.setenv("MONGO_DB_NAME", "prod")
        assert init.require_firebase_token()[1] == 401
        monkeypatch.delenv("E2E_TOKEN")
        monkeypatch.setenv("MONGO_DB_NAME", "e2e")
        assert init.require_firebase_token()[1] == 401
    with init.app.test_request_context("/dev/feed"):
        monkeypatch.setenv("E2E_TOKEN", "secret")
        assert init.require_firebase_token()[1] == 401  # everything else still needs a sign-in


def test_verify_marks_only_a_test_account_verified(e2e, monkeypatch):
    import firebase_admin.auth as fb

    class Account:
        uid = "tester-uid"

    updates = []
    monkeypatch.setattr(fb, "get_user_by_email", lambda email: Account(), raising=False)
    monkeypatch.setattr(fb, "update_user", lambda uid, **changes: updates.append((uid, changes)), raising=False)
    assert e2e("/e2e/verify", {"email": "e2e+abc123@example.com"}) == (200, {"verified": True})
    assert updates == [("tester-uid", {"email_verified": True})]
    # A real person's address is refused.
    assert e2e("/e2e/verify", {"email": "sam@gmail.com"})[0] == 400
    assert len(updates) == 1
