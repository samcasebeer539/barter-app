from models.game import Game, iso_utc
from backend import trades_collection, posts_collection, games_collection
from helpers import serialize_post, serialize_trade, game_histories

def open_offers_for(user):
    """OFFERS deck: your offers still waiting on the other player."""
    pending_game_ids = [
        g["_id"] for g in games_collection.find(
            {"initiator_user_id": user["_id"], "phase": "offer_pending"},
            {"_id": 1}
        )
    ]

    trades = list(
        trades_collection.find({
            "actor_id": user["_id"],
            "type": "offer",
            "game_id": {"$in": pending_game_ids},
        })
    )

    # All the target posts in one query.
    posts = {p["_id"]: p for p in posts_collection.find(
        {"_id": {"$in": [t.get("target_post_id") for t in trades]}})}
    # Each card shows its game's whole history.
    histories = game_histories({t["game_id"] for t in trades}, user)
    out = []
    for t in trades:
        post = posts.get(t.get("target_post_id"))
        item = serialize_trade(t)
        # When the offer runs out and is taken back by itself (the RESCIND timer).
        item["expiresAt"] = iso_utc(Game.offer_expires_at(t))
        if post:
            item["post"] = serialize_post(post)
        item.update(histories.get(t["game_id"], {}))
        out.append(item)
    return out
