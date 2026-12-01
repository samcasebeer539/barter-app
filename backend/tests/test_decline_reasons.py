"""Automatic declines carry their reason into the trade history, so the
app can say why (services/tradeService autoDeclineReason)."""
import pytest


@pytest.mark.parametrize("reason", ["post_traded", "account_deleted"])
def test_the_reason_reaches_the_history(api, user, post, game, turn, reason):
    from models.game import Game
    alice, bob = user("alice"), user("bob")
    gid = game(bob, alice, post(alice, "Lamp"), phase="barter", turn=alice)
    turn(gid, "offer", bob)
    turn(gid, "barter", alice, selected_post_ids=[])
    Game.force_decline(gid, lambda g: alice["_id"], reason)
    tab = api.get("/dev/trades/close_tab?history=1", as_="bob")[1]
    turns = tab["declined"][0]["turns"]
    assert [(t["type"], t.get("reason")) for t in turns][-1] == ("decline", reason)
