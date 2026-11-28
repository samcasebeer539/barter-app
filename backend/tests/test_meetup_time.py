"""Agreeing to a meetup: the time on the table must still be at least two
hours away, and only the latest WHERE / WHEN count."""
from datetime import datetime, timedelta, timezone

from bson import ObjectId

ACCEPT = "/dev/trades/trade_details/accept"


def _in(hours):
    return datetime.now(timezone.utc) + timedelta(hours=hours)


def _close_game(user, post, game, turn, when_at, older_when_at=None):
    alice, bob = user("alice"), user("bob")
    gid = game(bob, alice, post(alice), phase="close", turn=alice)
    turn(gid, "where", bob, location={"id": "x", "name": "Library"})
    if older_when_at is not None:
        turn(gid, "when", bob, proposed_at=older_when_at, proposed_time="Earlier pick",
             created_at=datetime.now(timezone.utc) - timedelta(hours=1))
    turn(gid, "when", bob, proposed_at=when_at, proposed_time="The pick")
    return str(gid)


def test_a_time_that_has_passed_cant_be_accepted(api, user, post, game, turn, phase_of):
    gid = _close_game(user, post, game, turn, when_at=_in(-3))
    status, body = api.post(ACCEPT, as_="alice", json={"gameId": gid})
    assert status == 409 and "Propose a new time" in body["error"]
    assert phase_of(ObjectId(gid)) == "close"   # still open: propose a new time


def test_a_time_under_two_hours_away_cant_be_accepted(api, user, post, game, turn):
    gid = _close_game(user, post, game, turn, when_at=_in(1.5))
    assert api.post(ACCEPT, as_="alice", json={"gameId": gid})[0] == 409


def test_a_time_more_than_two_hours_away_can(api, user, post, game, turn, db):
    gid = _close_game(user, post, game, turn, when_at=_in(3))
    assert api.post(ACCEPT, as_="alice", json={"gameId": gid})[0] == 200


def test_only_the_latest_time_counts(api, user, post, game, turn):
    # A good time proposed earlier doesn't rescue a newer one that's passed...
    gid = _close_game(user, post, game, turn, when_at=_in(-1), older_when_at=_in(72))
    assert api.post(ACCEPT, as_="alice", json={"gameId": gid})[0] == 409


def test_a_new_time_fixes_it(api, user, post, game, turn):
    # ...and a newer good time replaces an older one that's passed.
    gid = _close_game(user, post, game, turn, when_at=_in(72), older_when_at=_in(-1))
    assert api.post(ACCEPT, as_="alice", json={"gameId": gid})[0] == 200


def test_the_second_accept_is_checked_too(api, user, post, game, turn, db, phase_of):
    # Alice accepted while the time was fine; by Bob's turn it has passed.
    gid = _close_game(user, post, game, turn, when_at=_in(3))
    assert api.post(ACCEPT, as_="alice", json={"gameId": gid})[0] == 200
    db.trades_collection.update_many({"type": "when"}, {"$set": {"proposed_at": _in(-1)}})
    assert api.post(ACCEPT, as_="bob", json={"gameId": gid})[0] == 409
    assert phase_of(ObjectId(gid)) == "close"
