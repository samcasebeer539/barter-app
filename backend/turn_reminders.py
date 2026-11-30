"""Reminders when your turn is about to run out.

In bartering and settling details each turn has a 48-hour limit
(Game.TURN_TIME_LIMIT); when it runs out the trade is declined for you. A
background loop in each server process (started by gunicorn.conf.py) looks
every few minutes for turns with about WARN_BEFORE left and notifies the
player whose turn it is, once per turn.

Several processes may look at once: each game is claimed with an atomic
update (expiry_warned_turn = that turn's start) before notifying, so only
one of them sends it. A new turn has a new start, so it gets its own reminder.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

import backend
from models.game import Game
from push import destination_for, notify_user, post_title_of

WARN_BEFORE = timedelta(hours=6)
CHECK_EVERY_SECONDS = 10 * 60

log = logging.getLogger(__name__)


def remind_expiring_turns(now=None):
    """Notify every player with about WARN_BEFORE (or less) left on their
    turn who hasn't been reminded this turn. Returns how many were reminded."""
    now = now or datetime.now(timezone.utc)
    limit = Game.TURN_TIME_LIMIT
    games = backend.games_collection.find(
        {
            "phase": {"$in": list(Game.TURN_ENFORCED_PHASES)},
            # deadline (start + limit) is between now and now + WARN_BEFORE
            "turn_started_at": {"$lte": now - (limit - WARN_BEFORE), "$gt": now - limit},
        },
        {"turn_started_at": 1, "turn_user_id": 1, "target_post_id": 1, "phase": 1,
         "initiator_user_id": 1, "receiver_user_id": 1, "expiry_warned_turn": 1},
    )
    reminded = 0
    for doc in games:
        started = doc["turn_started_at"]
        if doc.get("expiry_warned_turn") == started:
            continue
        claimed = backend.games_collection.update_one(
            {"_id": doc["_id"], "turn_started_at": started, "expiry_warned_turn": {"$ne": started}},
            {"$set": {"expiry_warned_turn": started}},
        )
        if claimed.modified_count == 0:
            continue  # another process got it, or the turn just changed
        game = Game.from_doc({**doc, "cards": {}, "accepts": {}, "created_at": now, "updated_at": now})
        start = started if started.tzinfo else started.replace(tzinfo=timezone.utc)
        hours = max(1, round((start + limit - now).total_seconds() / 3600))
        body = (
            f"Your turn in the trade for “{post_title_of(doc['target_post_id'])}” ends in about "
            f"{hours} {'hour' if hours == 1 else 'hours'}. Make a move, or the trade will be declined."
        )
        try:
            notify_user(doc["turn_user_id"], "Your turn is running out", body,
                        destination_for(game, doc["turn_user_id"]))
            reminded += 1
        except Exception:
            log.exception("Couldn't send turn reminder")
    return reminded


def start_reminder_loop():
    """Run remind_expiring_turns every CHECK_EVERY_SECONDS in the background."""
    def loop():
        while True:
            try:
                remind_expiring_turns()
            except Exception:
                log.exception("Turn reminder check failed")
            time.sleep(CHECK_EVERY_SECONDS)

    threading.Thread(target=loop, daemon=True, name="turn-reminders").start()
