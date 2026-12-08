"""Trade notifications: agreed, declined, meetup reminders and review
nudges, and where each one opens the app (trade_notices.py,
turn_reminders.py)."""
from datetime import timedelta

import pytest

import push
import turn_reminders
from conftest import NOW
from models.game import Game

TOKENS = {"alice": "ExponentPushToken[alice]", "bob": "ExponentPushToken[bob]", "cara": "ExponentPushToken[cara]"}


@pytest.fixture
def outbox(monkeypatch):
    box = []
    monkeypatch.setattr(push, "_post", lambda messages: box.extend(messages) or [{"status": "ok"}] * len(messages))
    monkeypatch.setattr(push, "_in_background", lambda fn: fn())
    return box


@pytest.fixture
def people(api, user):
    made = {name: user(name) for name in ("alice", "bob", "cara")}
    for name in made:
        api.post("/dev/push_token", as_=name, json={"token": TOKENS[name]})
    return made


def to(outbox, name):
    return [m for m in outbox if m["to"] == TOKENS[name]]


def close_deal(game, turn, people, lamp, chair, meetup_in=timedelta(hours=26)):
    alice, bob = people["alice"], people["bob"]
    gid = game(bob, alice, lamp, phase="close", initiator_cards=[chair], turn=alice)
    turn(gid, "where", alice, location_name="Library", location={"id": "x", "name": "Library"})
    turn(gid, "when", bob, proposed_at=NOW() + meetup_in, proposed_time="Tomorrow 2:00 PM")
    return gid


def test_trade_agreed_tells_the_other_player_where_and_when(api, people, post, game, turn, outbox, db):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = close_deal(game, turn, people, lamp, chair)
    api.post("/dev/trades/trade_details/accept", as_="alice", json={"gameId": str(gid)})
    outbox.clear()
    api.post("/dev/trades/trade_details/accept", as_="bob", json={"gameId": str(gid)})  # Bob's accept agrees it
    [agreed] = to(outbox, "alice")
    assert agreed["title"] == "Trade agreed"
    # Alice gets Bob's chair (her lamp is what she gives).
    assert agreed["body"] == "Bob accepted your trade for “Chair”. Meet at Library, Tomorrow 2:00 PM."
    assert agreed["data"] == {"screen": "barter", "tab": "close", "gameId": str(gid)}
    assert to(outbox, "bob") == []  # he just did it
    assert db.games_collection.find_one({"_id": gid}).get("meetup_at") is not None


def test_declined_offer_and_declined_trade(api, people, post, outbox):
    alice, bob = people["alice"], people["bob"]
    lamp, vase, chair = post(alice, "Lamp"), post(alice, "Vase"), post(bob, "Chair")
    early = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    outbox.clear()
    api.post("/dev/trades/trade_details/decline", as_="alice", json={"gameId": early})
    [declined] = outbox
    assert declined["to"] == TOKENS["bob"] and declined["body"] == "Alice declined your offer on “Lamp”."
    assert declined["data"] == {"screen": "barter", "tab": "open", "gameId": early}  # his DECLINED OFFERS

    late = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(vase)})[1]["gameId"]
    api.post("/dev/trades/barter", as_="alice", json={"gameId": late, "selectedPostIds": [str(chair)]})
    outbox.clear()
    api.post("/dev/trades/trade_details/decline", as_="bob", json={"gameId": late})
    [declined] = outbox
    # Alice would have got Bob's chair: that's what she's told about.
    assert declined["to"] == TOKENS["alice"] and declined["body"] == "Bob declined your trade for “Chair”."
    assert declined["data"] == {"screen": "barter", "tab": "close", "gameId": late}  # DECLINED TRADES


def test_items_traded_elsewhere_decline_the_other_trades(api, people, post, game, turn, outbox):
    alice, bob, cara = people["alice"], people["bob"], people["cara"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = close_deal(game, turn, people, lamp, chair)
    caras = game(cara, alice, lamp, phase="offer_pending")
    api.post("/dev/trades/trade_details/accept", as_="alice", json={"gameId": str(gid)})
    outbox.clear()
    api.post("/dev/trades/trade_details/accept", as_="bob", json={"gameId": str(gid)})
    [message] = to(outbox, "cara")
    assert message["body"] == "“Lamp” was traded in another deal, so your trade with Alice was declined."
    assert message["data"] == {"screen": "barter", "tab": "open", "gameId": str(caras)}


def test_blocking_doesnt_tell_the_blocked_person(api, people, post, game, outbox):
    alice, bob = people["alice"], people["bob"]
    game(bob, alice, post(alice, "Lamp"), phase="barter", turn=alice)
    outbox.clear()
    api.post("/dev/block", as_="alice", json={"userId": str(bob["_id"])})
    assert outbox == []


def test_turn_ran_out_tells_both_without_anyone_opening_it(people, post, game, outbox, phase_of):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = game(bob, alice, lamp, phase="barter", turn=alice, initiator_cards=[chair], receiver_cards=[lamp],
               turn_started_at=NOW() - Game.TURN_TIME_LIMIT - timedelta(minutes=1))
    turn_reminders.check_all()
    assert phase_of(gid) == "declined"
    # Each is told what they'd have got: Alice the chair, Bob the lamp.
    assert to(outbox, "alice")[0]["body"] == "Your turn ran out, so your trade for “Chair” was declined."
    assert to(outbox, "bob")[0]["body"] == "Alice's turn ran out, so your trade for “Lamp” was declined."
    assert to(outbox, "bob")[0]["data"]["tab"] == "close"  # DECLINED TRADES


def test_meetup_reminder_an_hour_before_once_for_both(people, post, game, turn, outbox, db):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = game(bob, alice, lamp, phase="agreed", initiator_cards=[chair], meetup_at=NOW() + timedelta(minutes=50))
    turn(gid, "where", alice, location_name="Library")
    assert turn_reminders.remind_meetups() == 1
    # Each is told what they're getting: Alice the chair, Bob the lamp.
    assert to(outbox, "alice")[0]["body"] == "You're meeting Bob in about an hour at Library for “Chair”."
    assert to(outbox, "bob")[0]["body"] == "You're meeting Alice in about an hour at Library for “Lamp”."
    assert to(outbox, "bob")[0]["data"] == {"screen": "barter", "tab": "close", "gameId": str(gid)}
    assert turn_reminders.remind_meetups() == 0  # once


def test_meetup_reminder_names_every_item_each_player_gets(people, post, game, turn, outbox):
    alice, bob = people["alice"], people["bob"]
    lamp, vase = post(alice, "Lamp"), post(alice, "Vase")
    chair, rug, mug = post(bob, "Chair"), post(bob, "Rug"), post(bob, "Mug")
    game(bob, alice, lamp, phase="agreed", initiator_cards=[chair, rug, mug], receiver_cards=[lamp, vase],
         meetup_at=NOW() + timedelta(minutes=50))
    assert turn_reminders.remind_meetups() == 1
    assert to(outbox, "bob")[0]["body"] == "You're meeting Alice in about an hour for “Lamp” and “Vase”."
    assert to(outbox, "alice")[0]["body"] == "You're meeting Bob in about an hour for “Chair” and 2 more items."


def test_no_meetup_reminder_too_early(people, post, game, outbox):
    alice, bob = people["alice"], people["bob"]
    game(bob, alice, post(alice), phase="agreed", meetup_at=NOW() + timedelta(hours=5))
    assert turn_reminders.remind_meetups() == 0 and outbox == []


def test_review_nudge_after_the_meetup_only_for_who_hasnt_reviewed(people, post, game, turn, outbox):
    alice, bob = people["alice"], people["bob"]
    gid = game(bob, alice, post(alice, "Lamp"), phase="agreed", meetup_at=NOW() - timedelta(hours=3))
    turn(gid, "review", bob, rating=5)
    assert turn_reminders.nudge_reviews() == 1
    assert [m["to"] for m in outbox] == [TOKENS["alice"]]
    assert outbox[0]["title"] == "How did it go?"
    assert outbox[0]["body"] == "Leave a review for your trade with Bob to finish it."
    assert outbox[0]["data"]["tab"] == "close"
    assert turn_reminders.nudge_reviews() == 0


def test_no_review_nudge_before_the_meetup_is_over(people, post, game, outbox):
    alice, bob = people["alice"], people["bob"]
    game(bob, alice, post(alice), phase="agreed", meetup_at=NOW() - timedelta(minutes=30))
    assert turn_reminders.nudge_reviews() == 0 and outbox == []


def test_one_failing_check_doesnt_stop_the_others(monkeypatch, people, post, game, outbox):
    alice, bob = people["alice"], people["bob"]
    game(bob, alice, post(alice), phase="agreed", meetup_at=NOW() + timedelta(minutes=30))

    def broken(now=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(turn_reminders, "remind_expiring_turns", broken)
    turn_reminders.check_all()
    assert len(outbox) == 2  # the meetup reminder still went out


# ── each notice names the right items for whoever gets it ─────────────────────

def test_your_turn_names_what_this_player_gets_or_who_its_with(api, people, post, outbox):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    assert to(outbox, "alice")[0]["body"] == "Bob made an offer on your “Lamp”."
    outbox.clear()
    api.post("/dev/trades/barter", as_="alice", json={"gameId": gid, "selectedPostIds": [str(chair)]})
    assert to(outbox, "bob")[0]["body"] == "Alice made a move in your trade for “Lamp”."  # Bob gets the lamp
    outbox.clear()
    api.post("/dev/trades/stall", as_="bob", json={"gameId": gid})
    assert to(outbox, "alice")[0]["body"] == "Bob made a move in your trade for “Chair”."  # Alice gets the chair


def test_your_turn_with_nothing_coming_names_the_other_player(people, post, game, outbox):
    from trade_notices import after_move
    alice, bob = people["alice"], people["bob"]
    lamp = post(alice, "Lamp")
    gid = game(bob, alice, lamp, phase="barter", turn=alice, receiver_cards=[lamp])
    g = Game.get(gid)
    after_move(g, {"type": "stall", "actor_id": bob["_id"]}, "barter", bob["_id"])
    # Bob hasn't put anything in: not "your trade for “Lamp”" (Alice's own).
    assert to(outbox, "alice")[0]["body"] == "Bob made a move in your trade."


def test_a_question_played_as_a_turn_names_the_post_and_the_question(api, people, post, outbox):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    api.post("/dev/trades/barter", as_="alice", json={"gameId": gid, "selectedPostIds": [str(chair)]})
    outbox.clear()
    api.post("/dev/trades/query", as_="bob", json={"gameId": gid, "targetPostId": str(lamp), "message": "Dimmable?"})
    [message] = to(outbox, "alice")
    assert (message["title"], message["body"]) == ("Your turn", "Bob asked about your “Lamp”: Dimmable?")
    assert message["data"]["tab"] == "barter"


def test_turn_running_out_while_bartering_names_what_they_get(people, post, game, outbox):
    alice, bob = people["alice"], people["bob"]
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    game(bob, alice, lamp, phase="barter", turn=alice, initiator_cards=[chair], receiver_cards=[lamp],
         turn_started_at=NOW() - timedelta(hours=44))
    turn_reminders.remind_expiring_turns()
    assert to(outbox, "alice")[0]["body"] == (
        "Your turn in your trade for “Chair” ends in about 4 hours. Make a move, or the trade will be declined.")


def test_the_offerer_withdrawing_isnt_called_declining_your_offer(api, people, post, outbox):
    alice = people["alice"]
    lamp = post(alice, "Lamp")
    gid = api.post("/dev/trades/offer", as_="bob", json={"targetPostId": str(lamp)})[1]["gameId"]
    outbox.clear()
    api.post("/dev/trades/trade_details/decline", as_="bob", json={"gameId": gid})
    [message] = to(outbox, "alice")
    assert message["body"] == "Bob withdrew their offer on your “Lamp”."
    assert message["data"]["screen"] == "profile"


def test_a_member_leaving_ends_an_offer_on_your_post(people, post, game, outbox):
    from trade_notices import after_move
    alice, bob = people["alice"], people["bob"]
    lamp = post(alice, "Lamp")
    gid = game(bob, alice, lamp, phase="declined", receiver_cards=[lamp])
    after_move(Game.get(gid), {"type": "decline", "reason": "account_deleted", "actor_id": bob["_id"]}, "offer_pending", alice["_id"])
    assert to(outbox, "alice")[0]["body"] == "The offer on your “Lamp” ended because the other member left Win-Win."
