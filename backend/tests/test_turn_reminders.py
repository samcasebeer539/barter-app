"""Reminders when your turn is about to run out (turn_reminders.py)."""
from datetime import timedelta

import pytest

import push
from conftest import NOW
from models.game import Game
from turn_reminders import WARN_BEFORE, remind_expiring_turns

TOKEN = "ExponentPushToken[alice]"
LIMIT = Game.TURN_TIME_LIMIT


@pytest.fixture
def outbox(monkeypatch):
    box = []
    monkeypatch.setattr(push, "_post", lambda messages: box.extend(messages) or [{"status": "ok"}] * len(messages))
    monkeypatch.setattr(push, "_in_background", lambda fn: fn())
    return box


def started_ago(hours):
    return NOW() - timedelta(hours=hours)


def test_reminds_the_player_whose_turn_is_running_out_once(api, user, post, game, outbox):
    alice, bob = user("alice"), user("bob")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    lamp = post(bob, "Lamp")
    gid = game(alice, bob, lamp, phase="close", turn=alice, turn_started_at=started_ago(44))
    assert remind_expiring_turns() == 1
    [message] = outbox
    assert message["to"] == TOKEN and message["title"] == "Your turn is running out"
    assert "“Lamp” ends in about 4 hours" in message["body"]
    assert message["data"] == {"screen": "barter", "tab": "close", "gameId": str(gid)}
    assert remind_expiring_turns() == 0  # only once per turn
    assert len(outbox) == 1


def test_a_new_turn_gets_its_own_reminder(api, user, post, game, db, outbox):
    alice, bob = user("alice"), user("bob")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    gid = game(alice, bob, post(bob), phase="barter", turn=alice, turn_started_at=started_ago(45))
    assert remind_expiring_turns() == 1
    db.games_collection.update_one({"_id": gid}, {"$set": {"turn_started_at": started_ago(43)}})
    assert remind_expiring_turns() == 1


@pytest.mark.parametrize("hours_in, phase", [
    (10, "barter"),     # plenty of time left
    (49, "barter"),     # already over (declined when next looked at)
    (45, "offer_pending"),  # no turn timer
    (45, "agreed"),
])
def test_no_reminder_otherwise(api, user, post, game, outbox, hours_in, phase):
    alice, bob = user("alice"), user("bob")
    api.post("/dev/push_token", as_="alice", json={"token": TOKEN})
    game(alice, bob, post(bob), phase=phase, turn=alice, turn_started_at=started_ago(hours_in))
    assert remind_expiring_turns() == 0 and outbox == []


def test_the_window_matches_the_setting():
    assert WARN_BEFORE < LIMIT
