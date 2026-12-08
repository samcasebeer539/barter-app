"""Push notifications: registering phones, and "your turn" notices (push.py,
routes/dev/push_token, models/game.turn_notice)."""
import json

import pytest

import push

TOKEN = "ExponentPushToken[abc123]"
OTHER = "ExponentPushToken[def456]"


class Box(list):
    pass


@pytest.fixture
def outbox(monkeypatch):
    box = Box()
    box.tickets = None

    def fake_post(messages):
        box.extend(messages)
        return box.tickets or [{"status": "ok"} for _ in messages]

    monkeypatch.setattr(push, "_post", fake_post)
    monkeypatch.setattr(push, "_in_background", lambda fn: fn())
    return box


def tokens_of(db, who):
    return db.user_data_collection.find_one({"_id": who["_id"]}).get("push_tokens", [])


def test_registering_a_phone(api, user, db):
    alice = user("alice")
    assert api.post("/dev/push_token", as_="alice", json={"token": TOKEN})[0] == 200
    assert api.post("/dev/push_token", as_="alice", json={"token": TOKEN})[0] == 200  # no duplicate
    assert tokens_of(db, alice) == [TOKEN]
    assert api.post("/dev/push_token", as_="alice", json={"token": "not a token"})[0] == 400
    assert api.delete("/dev/push_token", as_="alice", json={"token": TOKEN})[0] == 200
    assert tokens_of(db, alice) == []


def test_a_phone_belongs_to_one_account(api, user, db):
    alice, bob = user("alice"), user("bob")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    api.post("/dev/push_token", as_="bob", json={"token": TOKEN})  # signed in on Alice's phone
    assert tokens_of(db, alice) == [] and tokens_of(db, bob) == [TOKEN]


def test_tokens_are_never_shown_to_anyone(api, user):
    user("alice"), user("bob")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    alice_id = api.get("/dev/user_data", as_="alice")[1]["_id"]
    assert "push_tokens" not in api.get("/dev/user_data", as_="alice")[1]
    assert TOKEN not in json.dumps(api.get(f"/dev/users/{alice_id}", as_="bob")[1])


def test_an_offer_tells_the_owner_its_their_turn(api, user, post, outbox):
    alice, _bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    api.post("/dev/push_token", as_="bob", json={"token": OTHER})
    _, body = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})
    [message] = outbox
    assert message["to"] == TOKEN and message["title"] == "Your turn"
    assert "made an offer on" in message["body"] and "Lamp" in message["body"]
    assert message["data"] == {"screen": "profile", "gameId": body["gameId"]}  # offers arrive on your profile


def test_each_move_that_passes_the_turn_notifies_the_other_player(api, user, post, outbox):
    alice, bob = user("alice"), user("bob")
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    api.post("/dev/push_token", as_="bob", json={"token": OTHER})
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    outbox.clear()
    api.post("/dev/trades/barter", as_="alice", json={"gameId": gid, "selectedPostIds": [str(chair)]})
    assert [m["to"] for m in outbox] == [OTHER]  # Bob's turn now
    assert outbox[0]["data"] == {"screen": "barter", "tab": "barter", "gameId": gid}
    outbox.clear()
    api.post("/dev/trades/stall", as_="bob", json={"gameId": gid})
    assert [m["to"] for m in outbox] == [TOKEN]
    assert "made a move in your trade for" in outbox[0]["body"]


def test_no_notice_when_notifications_are_off(api, user, post, outbox):
    alice, _bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    api.patch("/dev/update_user", as_="alice", json={"is_notifications_allowed": False})
    api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})
    assert outbox == []


def test_a_question_on_your_post_and_its_answer(api, user, post, outbox):
    alice, _bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    api.post("/dev/push_token", as_="bob", json={"token": OTHER})
    _, body = api.post("/dev/trades/query", as_="bob", json={"targetPostId": str(lamp), "message": "Is it  still\nworking?"})
    [asked] = outbox
    assert asked["to"] == TOKEN and asked["title"] == "New question"
    assert asked["body"] == "Bob asked about your \u201cLamp\u201d: Is it still working?"
    assert asked["data"] == {"screen": "profile", "gameId": body["gameId"]}
    outbox.clear()
    api.post("/dev/trades/answer", as_="alice", json={"queryId": body["tradeId"], "message": "Yes"})
    [answered] = outbox
    assert answered["to"] == OTHER and answered["title"] == "Question answered"
    assert "Alice answered your question about \u201cLamp\u201d: Yes" == answered["body"]
    assert answered["data"] == {"screen": "barter", "tab": "open", "gameId": body["gameId"]}


def test_long_questions_are_shortened():
    assert push.short("word " * 100).endswith("\u2026") and len(push.short("word " * 100)) <= 120
    assert push.short("short one") == "short one"


def test_phones_expo_says_are_gone_are_dropped(api, user, post, outbox, db):
    alice, _bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    outbox.tickets = [{"status": "error", "details": {"error": "DeviceNotRegistered"}}]
    api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})
    assert tokens_of(db, alice) == []


def test_a_push_failure_never_breaks_the_move(api, user, post, monkeypatch, phase_of):
    alice, _bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})

    def broken(messages):
        raise OSError("Expo is down")

    monkeypatch.setattr(push, "_post", broken)
    monkeypatch.setattr(push, "_in_background", lambda fn: fn())
    status, body = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})
    from bson import ObjectId

    assert status == 201 and phase_of(ObjectId(body["gameId"])) == "offer_pending"


def test_owner_asking_an_offerer_goes_to_the_offerers_profile(api, user, post, outbox):
    alice, bob = user("alice"), user("bob")
    lamp, guitar = post(alice, "Lamp"), post(bob, "Guitar")
    api.post("/dev/push_token", as_="bob", json={"token": OTHER})
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    outbox.clear()
    # Alice asks Bob about his guitar from her profile (his offer on her lamp).
    status, body = api.post("/dev/trades/query", as_="alice",
                            json={"gameId": gid, "targetPostId": str(guitar), "message": "Any scratches?"})
    assert status == 201
    [message] = outbox
    assert message["to"] == OTHER and message["body"] == "Alice asked about your “Guitar”: Any scratches?"
    assert message["data"] == {"screen": "profile", "gameId": gid}
    # ...and it's listed on Bob's profile, under his guitar, for him to answer.
    _, incoming = api.get("/dev/trades/incoming_queries", as_="bob")
    assert [(q["targetPostId"], q["question"], q["fromUserName"]) for q in incoming] == [
        (str(guitar), "Any scratches?", "Alice")]


def test_every_question_carries_its_item(api, user, post, db):
    alice, bob = user("alice"), user("bob")
    lamp, guitar = post(alice, "Lamp"), post(bob, "Guitar")
    api.post("/dev/trades/query", as_="bob", json={"targetPostId": str(lamp), "message": "Size?"})
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    api.post("/dev/trades/query", as_="alice", json={"gameId": gid, "targetPostId": str(guitar), "message": "Tuned?"})
    saved = {q["messages"][0]["message"]: q.get("post_name") for q in db.trades_collection.find({"type": "query"})}
    assert saved == {"Size?": "Lamp", "Tuned?": "Guitar"}
    # Alice's own questions to Bob (her profile) and Bob's incoming ones say what they're about.
    _, page = api.get("/dev/profile_page", as_="alice")
    assert [q["itemName"] for q in page["incomingOffers"][0]["myQueries"]] == ["Guitar"]
    _, incoming = api.get("/dev/trades/incoming_queries", as_="bob")
    assert [q["itemName"] for q in incoming] == ["Guitar"]
