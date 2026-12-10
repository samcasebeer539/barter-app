"""Acting on reports: removing a post, banning an account, and undoing
either. Used by the admin review page (routes/admin/route.py), reached
from the links in each report email.

- Removing a post hides it everywhere (feed, search, profiles, a tap from
  an old screen) and ends its trades as an ordinary decline by its owner,
  so nobody learns a report led to it. Its photos and record are kept, as
  evidence and so it can be restored.
- Banning an account disables its Firebase sign-in and logs it out, makes
  the server refuse it straight away, hides its posts, and ends its trades
  the way a deleted account's end ("the other member left Win-Win").
  Unbanning reverses all of that but the ended trades.
- Every action is recorded on the report (its `actions` list), and the
  report's status becomes "actioned" or "dismissed".
"""
import logging
from datetime import datetime, timezone

from backend import games_collection, posts_collection, reports_collection, user_data_collection
from models.game import Game

log = logging.getLogger(__name__)

ACTIONS = ("remove_post", "restore_post", "ban", "unban", "dismiss")


def _now():
    return datetime.now(timezone.utc)


def _record(report_id, action, detail=None, status="actioned"):
    reports_collection.update_one(
        {"_id": report_id},
        {"$set": {"status": status, "updated_at": _now()},
         "$push": {"actions": {"action": action, "at": _now(), **(detail or {})}}},
    )


def _open_games_with(post_ids):
    return games_collection.find({
        **Game._posts_query(post_ids),
        "phase": {"$nin": Game.CLOSED_PHASES},
    }, {"_id": 1})


def remove_post(post_id, report_id=None):
    """Hide the post and end its trades as its owner's decline. Returns how
    many trades ended, or None if there's no such post."""
    post = posts_collection.find_one({"_id": post_id}, {"user_id": 1})
    if not post:
        return None
    posts_collection.update_one({"_id": post_id}, {"$set": {"removed": True, "removed_at": _now()}})
    owner = post["user_id"]
    # An ordinary decline by the owner: "Bob declined…", no reason shown.
    ended = sum(Game.force_decline(doc["_id"], lambda g: owner, "removed") for doc in _open_games_with([post_id]))
    if report_id:
        _record(report_id, "remove_post", {"post_id": post_id, "trades_ended": ended})
    return ended


def restore_post(post_id, report_id=None):
    """Show the post again. (Trades it was in stay declined.)"""
    found = posts_collection.update_one({"_id": post_id}, {"$unset": {"removed": "", "removed_at": ""}}).matched_count
    if found and report_id:
        _record(report_id, "restore_post", {"post_id": post_id})
    return bool(found)


def _firebase_disable(uid, disabled):
    from firebase_admin import auth as firebase_auth

    firebase_auth.update_user(uid, disabled=disabled)
    if disabled:
        # Logs them out everywhere: their saved sign-in can't be renewed.
        firebase_auth.revoke_refresh_tokens(uid)


def ban(user_id, report_id=None):
    """Suspend the account. Returns how many trades ended, or None if
    there's no such user."""
    user = user_data_collection.find_one({"_id": user_id}, {"firebase_uid": 1})
    if not user:
        return None
    user_data_collection.update_one({"_id": user_id}, {"$set": {"banned": True, "banned_at": _now()}})
    try:
        if user.get("firebase_uid"):
            _firebase_disable(user["firebase_uid"], True)
    except Exception:
        # The server refuses them anyway (init.py); the sign-in just isn't
        # disabled yet. Logged, so it reaches Sentry.
        log.exception("Couldn't disable the Firebase sign-in of %s", user_id)
    posts_collection.update_many({"user_id": user_id}, {"$set": {"owner_banned": True}})
    ongoing = games_collection.find({
        "$or": [{"initiator_user_id": user_id}, {"receiver_user_id": user_id}],
        "phase": {"$nin": Game.CLOSED_PHASES},
    }, {"_id": 1})
    ended = sum(Game.force_decline(doc["_id"], lambda g: user_id, "account_suspended") for doc in ongoing)
    if report_id:
        _record(report_id, "ban", {"user_id": user_id, "trades_ended": ended})
    return ended


def unban(user_id, report_id=None):
    """Let the account back in and show its posts again (not any post
    removed on its own)."""
    user = user_data_collection.find_one({"_id": user_id}, {"firebase_uid": 1})
    if not user:
        return False
    user_data_collection.update_one({"_id": user_id}, {"$unset": {"banned": "", "banned_at": ""}})
    try:
        if user.get("firebase_uid"):
            _firebase_disable(user["firebase_uid"], False)
    except Exception:
        log.exception("Couldn't re-enable the Firebase sign-in of %s", user_id)
    posts_collection.update_many({"user_id": user_id}, {"$unset": {"owner_banned": ""}})
    if report_id:
        _record(report_id, "unban", {"user_id": user_id})
    return True


def dismiss(report_id):
    _record(report_id, "dismiss", status="dismissed")
    return True
