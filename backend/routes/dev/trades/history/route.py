from backend import games_collection, trades_collection
from routes.dev.trades.barter.route import games_in_phase_for_user

def history_for(user, status):
    """Finished trades (close tab; call Game.expire_overdue_for_user first),
    shaped like the BARTER tab's games.
    "completed"  accepted trades (both players reviewed, or you have)
    "declined"   trades declined after reaching barter (declines before
                 that are the open tab's DECLINED OFFERS)"""
    if status == "completed":
        # Plus deals you've reviewed that are waiting on the other player's
        # review; they're done as far as you're concerned.
        from routes.dev.trades.close.route import reviewed_by
        games = []
        for g in games_in_phase_for_user(user, ["completed", "agreed"]):
            if g["phase"] == "agreed":
                if not reviewed_by(g, user):
                    continue
                g["phase"] = "completed"
            games.append(g)
    else:
        games = games_in_phase_for_user(user, status)
    if status == "declined":
        games = [g for g in games if any(t.get("type") == "barter" for t in g["turns"])]

    # Most recent first.
    games.sort(key=lambda g: g["turns"][-1].get("created_at", "") if g["turns"] else "", reverse=True)
    return games


def history_counts_for(user):
    """How many ACCEPTED / DECLINED TRADES there are, without loading them
    (the close tab shows the counts before the lists are opened). Matches
    history_for; call Game.expire_overdue_for_user first."""
    mine = {"$or": [{"initiator_user_id": user["_id"]}, {"receiver_user_id": user["_id"]}]}
    completed = games_collection.count_documents({**mine, "phase": "completed"})
    agreed_ids = [g["_id"] for g in games_collection.find({**mine, "phase": "agreed"}, {"_id": 1})]
    if agreed_ids:
        completed += len(trades_collection.distinct("game_id", {
            "game_id": {"$in": agreed_ids}, "type": "review", "actor_id": user["_id"]}))
    declined_ids = [g["_id"] for g in games_collection.find({**mine, "phase": "declined"}, {"_id": 1})]
    declined = len(trades_collection.distinct(
        "game_id", {"game_id": {"$in": declined_ids}, "type": "barter"})) if declined_ids else 0
    return {"completed": completed, "declined": declined}
