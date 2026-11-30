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
