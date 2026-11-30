"""A move saves the game and logs the move together (txn.py): if logging
fails, the game isn't changed either. Needs a MongoDB replica set, which
CI's real-mongo job runs; skipped on the in-memory database."""
import pytest

import txn
from models.game import Game

needs_transactions = pytest.mark.skipif(
    not txn.transactions_supported(), reason="needs a MongoDB replica set (CI's real-mongo job)"
)


@needs_transactions
def test_a_move_that_cant_be_logged_doesnt_change_the_game(api, user, post, game, db, monkeypatch):
    alice, bob = user("alice"), user("bob")
    gid = game(alice, bob, post(bob), phase="barter", turn=alice)
    before = db.games_collection.find_one({"_id": gid})

    import models.game as model

    def broken_insert(*args, **kwargs):
        raise RuntimeError("history write failed")

    monkeypatch.setattr(model.trades_collection, "insert_one", broken_insert, raising=False)
    with pytest.raises(RuntimeError):
        g = Game.get(gid)
        g.apply_transition("stall", next_turn_user_id=bob["_id"])
        g.save_move({"game_id": gid, "type": "stall", "actor_id": alice["_id"], "messages": []})
    after = db.games_collection.find_one({"_id": gid})
    assert (after["rev"], after["turn_user_id"]) == (before["rev"], before["turn_user_id"])


@needs_transactions
def test_moves_still_save_and_log_inside_a_transaction(api, user, post, game, db):
    alice, bob = user("alice"), user("bob")
    gid = game(alice, bob, post(bob), phase="barter", turn=alice)
    assert api.post("/dev/trades/stall", as_="alice", json={"gameId": str(gid)})[0] == 200
    assert db.games_collection.find_one({"_id": gid})["turn_user_id"] == bob["_id"]
    assert db.trades_collection.count_documents({"game_id": gid, "type": "stall"}) == 1


def test_without_transactions_the_writes_still_happen(monkeypatch):
    calls = []
    monkeypatch.setattr(txn, "_supported", False)
    assert txn.run_in_transaction(lambda session: calls.append(session) or "done") == "done"
    assert calls == [None]
