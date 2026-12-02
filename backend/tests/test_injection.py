"""MongoDB operator injection: a JSON value like {"$ne": null} or
{"$gt": ""} sent where the server expects text, an id, a number or a
yes/no. If one reached a query or an update as is, it could match or
change records it shouldn't. Every route that takes JSON must refuse
them (4xx), never act on them (2xx) or crash (5xx).

(There's no SQL: the server uses MongoDB. Search reads plain text from
the address and escapes it, see test_feed_and_search.)"""
import pytest
from bson import ObjectId

OPERATORS = [{"$ne": None}, {"$gt": ""}, {"$regex": ".*"}, {"$where": "1"}, ["$ne", 1], {"$in": [1]}]


def bad(status):
    return 400 <= status < 500


@pytest.fixture
def world(api, user, post, game, turn):
    """Alice and Bob in a game in close, with posts and a pending question,
    so each route gets past its 'not found' checks to the field itself."""
    alice, bob = user("alice"), user("bob")
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = game(bob, alice, lamp, phase="close", initiator_cards=[chair], turn=alice)
    qid = turn(gid, "query", bob, target_post_id=lamp, messages=[{"message": "?", "sender_id": bob["_id"]}],
               answered_at=None)
    return {"gameId": str(gid), "lamp": str(lamp), "chair": str(chair), "bob": str(bob["_id"]), "queryId": str(qid)}


def cases(w):
    """(method, path, a valid-looking body) for every route that takes JSON."""
    return [
        ("post", "/dev/trades/offer", {"targetPostId": w["chair"]}),
        ("post", "/dev/trades/query", {"targetPostId": w["chair"], "message": "Hi"}),
        ("post", "/dev/trades/query", {"gameId": w["gameId"], "message": "Hi", "targetPostId": w["chair"]}),
        ("post", "/dev/trades/answer", {"queryId": w["queryId"], "message": "Yes"}),
        ("post", "/dev/trades/rescind", {"targetPostId": w["lamp"]}),
        ("post", "/dev/trades/barter", {"gameId": w["gameId"], "selectedPostIds": [w["chair"]]}),
        ("post", "/dev/trades/stall", {"gameId": w["gameId"]}),
        ("post", "/dev/trades/add", {"gameId": w["gameId"], "postId": w["chair"]}),
        ("post", "/dev/trades/subtract", {"gameId": w["gameId"], "postId": w["chair"]}),
        ("post", "/dev/trades/where", {"gameId": w["gameId"], "locationId": "alice-loc"}),
        ("post", "/dev/trades/when", {"gameId": w["gameId"], "proposedAt": "2030-01-01T10:00:00Z", "label": "Jan 1"}),
        ("post", "/dev/trades/trade_details/accept", {"gameId": w["gameId"]}),
        ("post", "/dev/trades/trade_details/decline", {"gameId": w["gameId"]}),
        ("post", "/dev/trades/review", {"gameId": w["gameId"], "rating": 5, "text": "Great"}),
        ("post", "/dev/posts", {"_id": str(ObjectId()), "post_title": "Vase", "description": "Blue"}),
        ("patch", f"/dev/posts/{w['lamp']}", {"post_title": "Lamp", "description": "Bright"}),
        ("patch", "/dev/update_user", {"bio": "Hi", "pronouns": "she/her", "phone": "555", "email_visible": True,
                                       "phone_visible": False, "is_location_allowed": True,
                                       "is_notifications_allowed": True}),
        ("put", "/dev/locations", {"locations": [{"id": "a", "name": "Park", "description": "",
                                                  "latitude": 1.0, "longitude": 1.0}]}),
        ("post", "/dev/block", {"userId": w["bob"]}),
        ("post", "/dev/report", {"userId": w["bob"], "postId": w["chair"], "reason": "spam", "note": "x"}),
        ("post", "/dev/push_token", {"token": "ExponentPushToken[abc]"}),
        ("delete", "/dev/push_token", {"token": "ExponentPushToken[abc]"}),
    ]


def call(api, method, path, body):
    fn = getattr(api, method)
    return fn(path, as_="alice", json=body)


def test_every_field_refuses_operators(api, world, db):
    before = {c: list(getattr(db, c).find()) for c in ("user_data_collection", "posts_collection", "games_collection")}
    accepted = []
    for method, path, body in cases(world):
        for field in body:
            for op in OPERATORS:
                status, _ = call(api, method, path, {**body, field: op})
                if not bad(status):
                    accepted.append((method.upper(), path, field, op, status))
    assert accepted == [], "Operators that got through:\n" + "\n".join(map(str, accepted))
    # Nothing was changed by any of them.
    after = {c: list(getattr(db, c).find()) for c in before}
    assert after == before


def test_create_user_refuses_operators(api, db):
    body = {"firstName": "New", "lastName": "Person", "acceptedTermsVersion": 2}
    for field in body:
        for op in OPERATORS:
            status, _ = api.post("/dev/create_user", as_="newbie", json={**body, field: op})
            assert bad(status), (field, op, status)
    assert db.user_data_collection.count_documents({}) == 0


def test_operators_in_the_address_are_just_text(api, user):
    user("alice")
    for path in ("/dev/users/{\"$ne\":null}", "/dev/posts/{\"$gt\":\"\"}", "/dev/feed/search?q[$ne]=x",
                 "/dev/feed/search?q={\"$regex\":\".*\"}"):
        status, _ = api.get(path, as_="alice")
        assert status < 500, (path, status)


def test_dollar_signs_in_text_are_fine(api, user):
    user("alice")
    status, _ = api.post("/dev/posts", as_="alice",
                         json={"_id": str(ObjectId()), "post_title": "$20 lamp", "description": "Worth $20, or $ne"})
    assert status == 201


def test_operators_nested_anywhere_are_refused(api, user):
    user("alice")
    status, body = api.put("/dev/locations", as_="alice", json={"locations": [
        {"id": "a", "name": {"$gt": ""}, "description": "", "latitude": 1, "longitude": 1}]})
    assert (status, body) == (400, {"error": "Invalid request"})


def test_yes_no_settings_must_be_true_or_false(api, user, db):
    bob = user("bob")
    for value in ("yes", 1, ["x"], {"a": 1}):
        status, _ = api.patch("/dev/update_user", as_="bob", json={"email_visible": value})
        assert status == 400, value
    assert api.patch("/dev/update_user", as_="bob", json={"email_visible": True})[0] == 200
    assert db.user_data_collection.find_one({"_id": bob["_id"]})["email_visible"] is True


def test_wrong_types_get_a_clear_message(api, user, post):
    user("alice"), user("bob")
    status, body = api.post("/dev/trades/offer", as_="alice", json={"targetPostId": ["not", "an", "id"]})
    assert (status, body) == (400, {"error": "Invalid targetPostId"})
    status, body = api.post("/dev/create_user", as_="newbie", json={"firstName": 42, "lastName": "X", "acceptedTermsVersion": 2})
    assert (status, body) == (400, {"error": "firstName must be text"})

"""create_user input checks that go beyond the basics: the body must be a JSON
object, names can't hide characters, and ordinary names are kept as typed."""
import pytest

from helpers import TERMS_VERSION


def sign_up(api, **fields):
    body = {"firstName": "Ana", "lastName": "Ruiz", "acceptedTermsVersion": TERMS_VERSION, **fields}
    return api.post("/dev/create_user", as_="newbie", json=body)


def no_account(db):
    return db.user_data_collection.count_documents({"firebase_uid": "newbie"}) == 0


@pytest.mark.parametrize("body", [[], ["Ana"], "Ana", 7])
def test_body_must_be_a_json_object(api, db, body):
    assert api.post("/dev/create_user", as_="newbie", json=body)[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("value", [{"$ne": ""}, ["Ana"], 42, True])
@pytest.mark.parametrize("field", ["firstName", "lastName"])
def test_names_must_be_text(api, db, field, value):
    assert sign_up(api, **{field: value})[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("name", [
    "Ana\x00",          # NUL
    "Ana\x07",          # bell
    "A\u202ena",        # right-to-left override
    "An\u200ba",        # zero-width space (also a way to sneak a word past the language filter)
    "\ufeffAna",        # byte-order mark
])
def test_names_with_hidden_characters_are_refused(api, db, name):
    assert sign_up(api, firstName=name)[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("raw, stored", [
    ("José", "José"),
    ("  Zoë   Quinn ", "Zoë Quinn"),      # extra spaces collapsed
    ("Ana\tMaría", "Ana María"),          # a tab becomes a space
    ("李小龍", "李小龍"),
    ("O'Brien", "O'Brien"),
    ("Anne-Marie", "Anne-Marie"),
    ("$mith", "$mith"),                   # a "$" inside a string value is harmless
])
def test_ordinary_names_are_kept(api, db, raw, stored):
    assert sign_up(api, firstName=raw)[0] == 201
    assert db.user_data_collection.find_one({"firebase_uid": "newbie"})["first_name"] == stored


def test_extra_fields_in_the_body_are_never_stored(api, db):
    status, _ = sign_up(api, is_admin=True, rating=5, firebase_uid="someone-else")
    assert status == 201
    doc = db.user_data_collection.find_one({"firebase_uid": "newbie"})
    assert doc.get("is_admin") is None and doc.get("rating") is None
    assert doc["firebase_uid"] == "newbie"