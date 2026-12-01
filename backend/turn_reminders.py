"""The background check behind time-based trade notifications.

Every few minutes, in each server process (started by gunicorn.conf.py):
  - turns with about WARN_BEFORE of their 48 hours left: remind that player;
  - turns that have run out: decline the trade now (it would otherwise wait
    until someone opened it), which sends the "turn ran out" notices;
  - agreed meetups starting within MEETUP_REMINDER: remind both players;
  - agreed meetups that ended REVIEW_AFTER ago: nudge whoever hasn't
    reviewed (once).

Several processes may run it at once: each notice is claimed with an atomic
update on the game first (a field recording it was sent), so only one of
them sends it. A turn's reminder is claimed per turn (by its start time),
so each new turn gets its own.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

import backend
import trade_notices
from models.game import Game

WARN_BEFORE = timedelta(hours=6)
MEETUP_REMINDER = timedelta(hours=1)
REVIEW_AFTER = timedelta(hours=2)
REVIEW_NUDGE_WINDOW = timedelta(days=14)  # older agreed deals aren't nudged
CHECK_EVERY_SECONDS = 5 * 60

log = logging.getLogger(__name__)


def _utc(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)  # Mongo hands back naive UTC


def _claim(game_id, match, mark):
    """Atomically mark a notice as sent; False if another process did."""
    return backend.games_collection.update_one({"_id": game_id, **match}, {"$set": mark}).modified_count == 1


def remind_expiring_turns(now=None):
    """Returns how many players were reminded."""
    now = now or datetime.now(timezone.utc)
    limit = Game.TURN_TIME_LIMIT
    reminded = 0
    for doc in backend.games_collection.find({
        "phase": {"$in": list(Game.TURN_ENFORCED_PHASES)},
        "turn_started_at": {"$lte": now - (limit - WARN_BEFORE), "$gt": now - limit},
    }):
        started = doc["turn_started_at"]
        if doc.get("expiry_warned_turn") == started:
            continue
        if not _claim(doc["_id"], {"turn_started_at": started, "expiry_warned_turn": {"$ne": started}},
                      {"expiry_warned_turn": started}):
            continue
        hours = max(1, round((_utc(started) + limit - now).total_seconds() / 3600))
        trade_notices.turn_running_out(Game.from_doc(doc), hours)
        reminded += 1
    return reminded


def decline_overdue_turns(now=None):
    """Decline trades whose turn has run out. Returns how many."""
    now = now or datetime.now(timezone.utc)
    docs = backend.games_collection.find({
        "phase": {"$in": list(Game.TURN_ENFORCED_PHASES)},
        "turn_started_at": {"$lte": now - Game.TURN_TIME_LIMIT},
    })
    return sum(1 for doc in docs if Game.from_doc(doc).expire_if_overdue(now))


def remind_meetups(now=None):
    now = now or datetime.now(timezone.utc)
    sent = 0
    for doc in backend.games_collection.find({
        "phase": "agreed",
        "meetup_at": {"$gt": now, "$lte": now + MEETUP_REMINDER},
        "meetup_reminded": {"$ne": True},
    }):
        if not _claim(doc["_id"], {"meetup_reminded": {"$ne": True}}, {"meetup_reminded": True}):
            continue
        minutes = round((_utc(doc["meetup_at"]) - now).total_seconds() / 60)
        trade_notices.meetup_soon(Game.from_doc(doc), minutes)
        sent += 1
    return sent


def nudge_reviews(now=None):
    now = now or datetime.now(timezone.utc)
    sent = 0
    for doc in backend.games_collection.find({
        "phase": "agreed",
        "meetup_at": {"$lte": now - REVIEW_AFTER, "$gt": now - REVIEW_NUDGE_WINDOW},
        "review_nudged": {"$ne": True},
    }):
        if not _claim(doc["_id"], {"review_nudged": {"$ne": True}}, {"review_nudged": True}):
            continue
        trade_notices.review_nudge(Game.from_doc(doc))
        sent += 1
    return sent


def check_all(now=None):
    for step in (remind_expiring_turns, decline_overdue_turns, remind_meetups, nudge_reviews):
        try:
            step(now)
        except Exception:
            log.exception("Trade check %s failed", step.__name__)


def start_reminder_loop():
    """Run check_all every CHECK_EVERY_SECONDS in the background."""
    def loop():
        while True:
            check_all()
            time.sleep(CHECK_EVERY_SECONDS)

    threading.Thread(target=loop, daemon=True, name="trade-checks").start()
