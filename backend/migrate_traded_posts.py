"""One-off: mark posts in deals that were already agreed or completed as
traded, by that deal (traded / traded_in, see Game.claim_cards), so they
leave the feed, search and other people's profiles. Safe to run more than
once. Run from backend/:  python migrate_traded_posts.py
"""
from backend import games_collection, posts_collection

marked = 0
for game in games_collection.find({"phase": {"$in": ["agreed", "completed"]}}, {"cards": 1}):
    ids = list({pid for side in (game.get("cards") or {}).values() for pid in side})
    if ids:
        result = posts_collection.update_many(
            {"_id": {"$in": ids}}, {"$set": {"traded": True, "traded_in": game["_id"]}}
        )
        marked += result.modified_count
print(f"Marked {marked} posts as traded")
