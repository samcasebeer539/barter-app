"""Objectionable language is refused before it's posted (content_filter.py),
without blocking ordinary listings."""
import pytest
from bson import ObjectId

from content_filter import is_objectionable

# Ordinary things people post, including words naive filters wrongly block.
ALLOWED = [
    "Vintage lamp, works great", "hell of a deal on this bike", "Damn good blender", "Scunthorpe United scarf",
    "Assassin's Creed game", "cocktail shaker", "shiitake mushroom kit", "Spice rack", "Spicy salsa",
    "Pussy willow branches", "screw driver set", "kill-a-watt meter", "Cockpit simulator", "bastard file set",
    "Gay pride flag", "lesbian fiction novels", "Trans rights tote bag", "queer theory books",
    "Fukuoka travel guide", "fire retardant blanket", "Pornchai's cookbook", "Chinking glasses",
    "Therapist's chair", "Moby Dick novel", "Breast pump, barely used", "Is it still available?", "Saturday at 3",
]
# Slurs, strong profanity, explicit and self-harm language, including dodges.
REFUSED = [
    "fuck this", "F*CK", "fvck", "fuuuuck you", "f.u.c.k", "f u c k off", "you're a sh1t", "son of a b!tch",
    "kill yourself", "go die", "retard", "f4ggot", "porn dvds", "whores", "Motherfucker", "kys", "fück",
    "assholes", "Bullshit price", "SHITTY camera",
]


@pytest.mark.parametrize("text", ALLOWED)
def test_ordinary_text_is_allowed(text):
    assert not is_objectionable(text)


@pytest.mark.parametrize("text", REFUSED)
def test_objectionable_text_is_caught(text):
    assert is_objectionable(text)


BAD = "f u c k this"


def test_every_place_people_write_is_filtered(api, user, post, game, turn):
    alice, bob = user("alice"), user("bob")
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    refused = lambda r: r[0] == 400 and "isn't allowed" in r[1]["error"]  # noqa: E731
    assert refused(api.post("/dev/posts", as_="alice", json={"_id": str(ObjectId()), "post_title": BAD}))
    assert refused(api.post("/dev/posts", as_="alice", json={"_id": str(ObjectId()), "post_title": "Ok", "description": BAD}))
    assert refused(api.patch(f"/dev/posts/{lamp}", as_="alice", json={"description": BAD}))
    assert refused(api.patch("/dev/update_user", as_="alice", json={"bio": BAD}))
    assert refused(api.patch("/dev/update_user", as_="alice", json={"pronouns": BAD}))
    assert refused(api.put("/dev/locations", as_="alice", json={"locations": [
        {"id": "a", "name": BAD, "description": "", "latitude": 1, "longitude": 1}]}))
    assert refused(api.post("/dev/trades/query", as_="bob", json={"targetPostId": str(lamp), "message": BAD}))
    assert refused(api.post("/dev/create_user", as_="newbie",
                            json={"firstName": BAD, "lastName": "X", "acceptedTermsVersion": 2}))
    # The same thing, written politely, goes through.
    assert api.patch(f"/dev/posts/{lamp}", as_="alice", json={"description": "Hell of a lamp"})[0] == 200
    agreed = game(bob, alice, lamp, phase="agreed", initiator_cards=[chair])
    assert refused(api.post("/dev/trades/review", as_="bob", json={"gameId": str(agreed), "rating": 1, "text": BAD}))
    assert api.post("/dev/trades/review", as_="bob", json={"gameId": str(agreed), "rating": 5, "text": "Great"})[0] == 201


def test_answers_are_filtered(api, user, post):
    user("alice"), user("bob")
    alice = api.get("/dev/user_data", as_="alice")[1]
    lamp = post({"_id": ObjectId(alice["_id"])}, "Lamp")
    status, body = api.post("/dev/trades/query", as_="bob", json={"targetPostId": str(lamp), "message": "Size?"})
    assert status == 201
    r = api.post("/dev/trades/answer", as_="alice", json={"queryId": body["tradeId"], "message": BAD})
    assert r[0] == 400 and "isn't allowed" in r[1]["error"]


def test_reports_can_quote_what_was_said(api, user):
    user("alice"), user("bob")
    bob = api.get("/dev/user_data", as_="bob")[1]
    status, _ = api.post("/dev/report", as_="alice", json={"userId": bob["_id"], "reason": "harassment", "note": f"He said '{BAD}'"})
    assert status in (200, 201)
