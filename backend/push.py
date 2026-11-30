"""Push notifications through Expo's push service (no keys needed on this
side: Expo holds the Apple/Google credentials for the app's builds).

The app registers each phone's Expo push token (POST /dev/push_token); a
user can have several phones. Sending happens on a background thread and
never fails the request that triggered it. Tokens Expo says are no longer
registered (app deleted, notifications off at the phone level) are dropped.

Respects the Notifications setting (is_notifications_allowed): off means
nothing is sent.
"""
import json
import logging
import re
import threading
import urllib.request

import backend

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
TIMEOUT = 10
TOKEN_PATTERN = re.compile(r"^Expo(nent)?PushToken\[[A-Za-z0-9_\-]+\]$")

log = logging.getLogger(__name__)


def is_push_token(value):
    return isinstance(value, str) and len(value) <= 200 and bool(TOKEN_PATTERN.match(value))


def _in_background(fn):
    threading.Thread(target=fn, daemon=True).start()


def _post(messages):
    """Send to Expo; returns its tickets (one per message)."""
    request = urllib.request.Request(
        EXPO_PUSH_URL,
        data=json.dumps(messages).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read()).get("data", [])


def _send(messages):
    try:
        tickets = _post(messages)
    except Exception:
        log.exception("Couldn't send push notifications")
        return
    gone = [
        message["to"]
        for message, ticket in zip(messages, tickets, strict=False)
        if ticket.get("status") == "error" and (ticket.get("details") or {}).get("error") == "DeviceNotRegistered"
    ]
    if gone:
        backend.user_data_collection.update_many({"push_tokens": {"$in": gone}}, {"$pull": {"push_tokens": {"$in": gone}}})


def notify_user(user_id, title, body, data=None):
    """Queue a notification to every phone this user has registered, unless
    they've turned notifications off. Returns how many phones it went to."""
    user = backend.user_data_collection.find_one(
        {"_id": user_id}, {"push_tokens": 1, "is_notifications_allowed": 1, "notifications_enabled": 1}
    )
    if not user:
        return 0
    if user.get("is_notifications_allowed", user.get("notifications_enabled", True)) is False:
        return 0
    tokens = [t for t in user.get("push_tokens") or [] if is_push_token(t)]
    if not tokens:
        return 0
    messages = [{"to": t, "title": title, "body": body, "data": data or {}, "sound": "default"} for t in tokens]
    _in_background(lambda: _send(messages))
    return len(tokens)


def destination_for(game, user_id):
    """Where a notification about this game should open the app for this
    player: the trade's own tab once bartering, before that the post owner's
    profile (offers and questions on their posts arrive there) or, for the
    other player, the barter screen's open tab (their offers and questions)."""
    data = {"gameId": str(game._id)}
    if game.phase in ("barter", "close"):
        return {**data, "screen": "barter", "tab": game.phase}
    if user_id == game.receiver_user_id:
        return {**data, "screen": "profile"}
    return {**data, "screen": "barter", "tab": "open"}


def first_name_of(user_id):
    user = backend.user_data_collection.find_one({"_id": user_id}, {"first_name": 1}) or {}
    return user.get("first_name") or "Someone"


def post_title_of(post_id):
    post = backend.posts_collection.find_one({"_id": post_id}, {"post_title": 1}) if post_id else None
    return (post or {}).get("post_title") or "your trade"


def short(text, limit=120):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"


def notify_question(game, asker_id, post_id, message):
    """A question asked outside a turn (before bartering): tell the other
    player. Never raises."""
    try:
        to = game.other_user(asker_id)
        body = f"{first_name_of(asker_id)} asked about \u201c{post_title_of(post_id)}\u201d: {short(message)}"
        notify_user(to, "New question", body, destination_for(game, to))
    except Exception:
        log.exception("Couldn't send question notification")


def notify_answer(game, query, answerer_id, message):
    """An answer to someone's question: tell the one who asked. Never raises."""
    try:
        to = query["actor_id"]
        about = query.get("target_post_id") or game.target_post_id
        body = f"{first_name_of(answerer_id)} answered your question about \u201c{post_title_of(about)}\u201d: {short(message)}"
        notify_user(to, "Question answered", body, destination_for(game, to))
    except Exception:
        log.exception("Couldn't send answer notification")
