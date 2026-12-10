"""The report review page and what its buttons do (routes/admin/route.py,
moderation.py, admin_links.py)."""
from datetime import timedelta

import pytest
from bson import ObjectId

import admin_links
import moderation
import push
from conftest import NOW


@pytest.fixture
def outbox(monkeypatch):
    box = []
    monkeypatch.setattr(push, "_post", lambda messages: box.extend(messages) or [{"status": "ok"}] * len(messages))
    monkeypatch.setattr(push, "_in_background", lambda fn: fn())
    return box


def phones(api, *names):
    for name in names:
        api.post("/dev/push_token", as_=name, json={"token": f"ExponentPushToken[{name}]"})


@pytest.fixture
def admin(monkeypatch):
    monkeypatch.setenv("ADMIN_SECRET", "test-secret")
    monkeypatch.setenv("PUBLIC_URL", "https://win-win.example.com")
    firebase = []
    monkeypatch.setattr(moderation, "_firebase_disable", lambda uid, disabled: firebase.append((uid, disabled)))
    return firebase


@pytest.fixture
def client():
    from init import app
    return app.test_client()


@pytest.fixture
def report(db):
    def make(reporter, reported, post_id=None, **fields):
        doc = {"_id": ObjectId(), "reporter_id": reporter["_id"], "reported_user_id": reported["_id"],
               "post_id": post_id, "reason": "inappropriate", "note": "Look at the photos",
               "status": "open", "created_at": NOW(), **fields}
        db.reports_collection.insert_one(doc)
        return doc["_id"]
    return make


def page(client, report_id, **extra):
    query = {"t": admin_links.token_for(report_id), **extra}
    return client.get("/admin/report", query_string=query)


def press(client, report_id, action):
    return client.post("/admin/report", data={"t": admin_links.token_for(report_id), "action": action})


# ── the links ─────────────────────────────────────────────────────────────────

def test_links_need_the_secret_and_only_work_for_their_report(admin, monkeypatch):
    rid = ObjectId()
    token = admin_links.token_for(rid)
    assert admin_links.report_id_from(token) == str(rid)
    assert admin_links.report_id_from(token[:-2] + "xx") is None  # tampered
    assert admin_links.report_id_from("") is None
    monkeypatch.setenv("ADMIN_SECRET", "another-secret")
    assert admin_links.report_id_from(token) is None  # signed by someone else


def test_links_run_out(admin, monkeypatch):
    token = admin_links.token_for(ObjectId())
    import itsdangerous
    real = itsdangerous.URLSafeTimedSerializer.loads

    def later(self, s, max_age=None, **kw):
        return real(self, s, max_age=-1, **kw)  # as if LINK_DAYS have passed
    monkeypatch.setattr(itsdangerous.URLSafeTimedSerializer, "loads", later)
    assert admin_links.report_id_from(token) is None


def test_no_secret_no_page(client, user, report, monkeypatch):
    monkeypatch.delenv("ADMIN_SECRET", raising=False)
    rid = report(user("alice"), user("bob"))
    monkeypatch.setenv("ADMIN_SECRET", "x")
    token = admin_links.token_for(rid)
    monkeypatch.delenv("ADMIN_SECRET")
    assert client.get("/admin/report", query_string={"t": token}).status_code == 404
    assert admin_links.link_for(rid) is None


def test_a_bad_token_is_not_found(admin, client):
    assert client.get("/admin/report", query_string={"t": "nope"}).status_code == 404
    assert client.post("/admin/report", data={"t": "nope", "action": "dismiss"}).status_code == 404


# ── the page ──────────────────────────────────────────────────────────────────

def test_the_page_shows_the_post_the_person_and_their_messages(admin, client, user, post, game, db, report):
    alice, bob = user("alice"), user("bob", bio="Trader of lamps", profile_photo="https://img.example/bob.jpg")
    lamp = post(bob, "Lamp <b>", description="Very bright", photos=["https://img.example/lamp1.jpg", "https://img.example/lamp2.jpg"])
    post(bob, "Chair")
    gid = game(alice, bob, lamp, phase="open")
    db.trades_collection.insert_one({"game_id": gid, "type": "query", "actor_id": alice["_id"], "created_at": NOW(),
                                     "messages": [{"sender_id": alice["_id"], "message": "Is it real?", "created_at": NOW()},
                                                  {"sender_id": bob["_id"], "message": "Get lost", "created_at": NOW()}]})
    report(alice, bob)  # an earlier one
    rid = report(alice, bob, lamp)
    response = page(client, rid)
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Lamp &lt;b&gt;" in html and "Lamp <b>" not in html  # escaped
    assert "Very bright" in html and "https://img.example/lamp2.jpg" in html
    assert "Trader of lamps" in html and "https://img.example/bob.jpg" in html
    assert "Chair" in html  # their other posts
    assert "1 other report about them" in html
    assert "Is it real?" in html and "Get lost" in html
    assert "Look at the photos" in html  # the reporter's note
    for label in ("Remove post", "Ban", "Dismiss"):
        assert label in html
    # Nothing leaks: no caching, no Referer to the photo host.
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_opening_a_link_changes_nothing(admin, client, user, post, db, report):
    bob = user("bob")
    lamp = post(bob, "Lamp")
    rid = report(user("alice"), bob, lamp)
    html = page(client, rid, do="ban").get_data(as_text=True)
    assert "Confirm below: Ban" in html
    assert not db.user_data_collection.find_one({"_id": bob["_id"]}).get("banned")
    assert db.reports_collection.find_one({"_id": rid})["status"] == "open"


# ── remove / restore a post ───────────────────────────────────────────────────

def test_removing_a_post_hides_it_and_ends_its_trades_as_the_owners_decline(admin, client, api, user, post, game, db, report, outbox, phase_of):
    alice, bob, cara = user("alice"), user("bob"), user("cara")
    lamp, chair = post(bob, "Lamp"), post(bob, "Chair")
    phones(api, "bob", "cara")
    offer = game(cara, bob, lamp, phase="offer_pending", turn=bob)
    other = game(cara, bob, chair, phase="offer_pending", turn=bob)
    rid = report(alice, bob, lamp)

    response = press(client, rid, "remove_post")
    assert response.status_code == 303 and "done=remove_post" in response.headers["Location"]
    assert db.posts_collection.find_one({"_id": lamp})["removed"] is True
    assert phase_of(offer) == "declined" and phase_of(other) == "offer_pending"
    decline = db.trades_collection.find_one({"game_id": offer, "type": "decline"})
    assert decline["actor_id"] == bob["_id"]  # reads as Bob's own decline
    [message] = [m for m in outbox if m["to"] == "ExponentPushToken[cara]"]
    assert message["body"] == "Bob declined your offer on “Lamp”."
    assert not [m for m in outbox if m["to"] == "ExponentPushToken[bob]"]  # the owner isn't told

    # Gone everywhere: feed, profile, a tap from an old screen, new trades.
    feed = api.get("/dev/feed", as_="alice")[1]
    titles = [p["post_title"] for p in (feed["posts"] if isinstance(feed, dict) else feed)]
    assert "Lamp" not in titles and "Chair" in titles
    assert [p["post_title"] for p in api.get(f"/dev/users/{bob['_id']}", as_="alice")[1]["posts"]] == ["Chair"]
    assert api.get(f"/dev/feed/{lamp}", as_="alice")[0] == 404
    assert api.post("/dev/trades/offer", as_="alice", json={"targetPostId": str(lamp)})[0] == 404
    # Gone from the owner's own deck too.
    assert [p["post_title"] for p in api.get("/dev/posts", as_="bob")[1]] == ["Chair"]

    report_doc = db.reports_collection.find_one({"_id": rid})
    assert report_doc["status"] == "actioned" and report_doc["actions"][0]["action"] == "remove_post"

    press(client, rid, "restore_post")
    assert "removed" not in db.posts_collection.find_one({"_id": lamp})
    assert phase_of(offer) == "declined"  # trades stay ended


# ── ban / unban ───────────────────────────────────────────────────────────────

def test_a_ban_signs_them_out_hides_them_and_ends_their_trades(admin, client, api, user, post, game, db, report, outbox, phase_of):
    alice, bob, cara = user("alice"), user("bob"), user("cara")
    lamp, rug = post(bob, "Lamp"), post(cara, "Rug")
    phones(api, "bob", "cara")
    gid = game(cara, bob, lamp, phase="barter", turn=cara, initiator_cards=[rug], receiver_cards=[lamp])
    rid = report(alice, bob, lamp)

    press(client, rid, "ban")
    assert admin == [("bob", True)]  # Firebase sign-in disabled
    assert db.user_data_collection.find_one({"_id": bob["_id"]})["banned"] is True
    assert phase_of(gid) == "declined"
    assert [m["body"] for m in outbox if m["to"] == "ExponentPushToken[cara]"] == [
        "Your trade for “Lamp” ended because the other member left Win-Win."]

    # Refused at once, even with a sign-in that hasn't run out; and suspended, not deleted.
    status, body = api.get("/dev/feed", as_="bob")
    assert (status, body.get("suspended")) == (403, True)
    assert api.get("/dev/user_data", as_="bob")[0] == 403
    assert api.delete("/dev/account", as_="bob")[0] == 403
    # Hidden from everyone else.
    assert api.get(f"/dev/users/{bob['_id']}", as_="alice")[0] == 404
    assert api.get(f"/dev/feed/{lamp}", as_="alice")[0] == 404

    press(client, rid, "unban")
    assert admin[-1] == ("bob", False)
    assert api.get("/dev/user_data", as_="bob")[0] == 200
    assert api.get(f"/dev/feed/{lamp}", as_="alice")[0] == 200


def test_unbanning_doesnt_bring_back_a_post_removed_on_its_own(admin, client, user, post, db, report):
    bob = user("bob")
    lamp, chair = post(bob, "Lamp"), post(bob, "Chair")
    rid = report(user("alice"), bob, lamp)
    press(client, rid, "remove_post")
    press(client, rid, "ban")
    press(client, rid, "unban")
    assert db.posts_collection.find_one({"_id": lamp}).get("removed") is True
    assert "owner_banned" not in db.posts_collection.find_one({"_id": chair})


def test_dismiss_and_unknown_actions(admin, client, user, db, report):
    rid = report(user("alice"), user("bob"))
    assert press(client, rid, "explode").status_code == 400
    assert press(client, rid, "remove_post").status_code == 400  # a report about a person has no post
    press(client, rid, "dismiss")
    assert db.reports_collection.find_one({"_id": rid})["status"] == "dismissed"


def test_a_ban_still_works_if_firebase_fails(admin, client, api, user, report, monkeypatch, caplog):
    def broken(uid, disabled):
        raise RuntimeError("firebase down")
    monkeypatch.setattr(moderation, "_firebase_disable", broken)
    bob = user("bob")
    press(client, report(user("alice"), bob), "ban")
    assert api.get("/dev/feed", as_="bob")[0] == 403
    assert "Couldn't disable the Firebase sign-in" in caplog.text


def test_old_reports_are_still_reviewable(admin, client, user, report):
    rid = report(user("alice"), user("bob"), created_at=NOW() - timedelta(days=30))
    assert page(client, rid).status_code == 200  # the link is new; the report's age doesn't matter
