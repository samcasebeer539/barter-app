"""Pending offers are taken back by themselves 90 days (about 3 months)
after they're made, the same as a RESCIND."""
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from models.game import Game


def _offer(api, user, post, db, days_ago):
    alice, bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    status, body = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})
    assert status == 201
    gid = ObjectId(body["gameId"])
    made = datetime.now(timezone.utc) - timedelta(days=days_ago)
    db.trades_collection.update_one({"game_id": gid, "type": "offer"}, {"$set": {"created_at": made}})
    return gid, lamp, alice, bob


@pytest.mark.parametrize("load", [
    ("bob", "/dev/trades/open_tab"),      # the offerer's OFFERS deck
    ("alice", "/dev/profile_page"),       # the owner's profile
    ("alice", "/dev/trades/incoming"),
])
def test_an_offer_over_90_days_old_is_taken_back_when_lists_load(api, user, post, db, phase_of, load):
    gid, lamp, *_ = _offer(api, user, post, db, days_ago=91)
    who, path = load
    assert api.get(path, as_=who)[0] == 200
    assert phase_of(gid) == "open"                      # back to questions only, like RESCIND
    assert db.trades_collection.count_documents({"game_id": gid, "type": "offer"}) == 0
    assert db.games_collection.find_one({"_id": gid})["cards"]["receiver"] == []
    assert api.get("/dev/trades/open_tab", as_="bob")[1]["offers"] == []
    assert api.get("/dev/trades/incoming", as_="alice")[1] == []


def test_a_younger_offer_stays_and_says_when_it_runs_out(api, user, post, db, phase_of):
    gid, *_ = _offer(api, user, post, db, days_ago=89)
    offers = api.get("/dev/trades/open_tab", as_="bob")[1]["offers"]
    assert phase_of(gid) == "offer_pending" and len(offers) == 1
    runs_out = datetime.fromisoformat(offers[0]["expiresAt"].replace("Z", "+00:00"))
    assert timedelta(hours=23) < runs_out - datetime.now(timezone.utc) < timedelta(days=1, hours=1)


def test_bartering_on_an_offer_that_ran_out_is_refused(api, user, post, db, phase_of):
    gid, _, alice, bob = _offer(api, user, post, db, days_ago=91)
    chair = post(bob, "Chair")
    status, body = api.post("/dev/trades/barter", as_="alice", json={"gameId": str(gid), "selectedPostIds": [str(chair)]})
    assert status == 409 and "ran out" in body["error"]
    assert phase_of(gid) == "open"


def test_offering_again_after_it_ran_out_starts_a_fresh_90_days(api, user, post, db, phase_of):
    gid, lamp, *_ = _offer(api, user, post, db, days_ago=91)
    api.get("/dev/trades/open_tab", as_="bob")
    assert api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[0] == 201
    assert phase_of(gid) == "offer_pending"
    assert Game.rescind_expired_offers_for_user(db.user_data_collection.find_one({"firebase_uid": "bob"})["_id"]) == 0
