"""Notifications about trades (sent with push.py).

After each saved move (Game.save_move calls after_move):
  - Your turn: an offer, or the turn passing while bartering or settling
    details. Questions asked as a turn say so.
  - Trade agreed: tells the player who didn't make the final accept, with
    the place and time; also records the meetup time for the reminders.
  - Declined: tells the other player (both, when a turn ran out). Not for
    blocks: the blocked person isn't told.

From the background check (turn_reminders.py): a turn running out, a
meetup coming up, and a nudge to review afterwards.

Each notice opens the app where that trade is (destination): your profile
for offers on your posts, else the barter screen on the trade's tab.
Nothing here raises: a notification problem must never undo a move.
"""
import logging

import backend
from push import first_name_of, notify_user, post_title_of, short

log = logging.getLogger(__name__)

TURN_PHASES = {"offer_pending", "barter", "close"}
BEFORE_BARTER = {"open", "offer_pending"}


def q(text):
    return f"\u201c{text}\u201d"


def titles_list(titles):
    """“Lamp”, “Lamp” and “Chair”, or “Lamp”, “Chair” and “Rug”."""
    quoted = [q(t) for t in titles]
    if len(quoted) <= 1:
        return "".join(quoted)
    return f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def receiving(game, user_id):
    """What this player gets in the trade: the other side's cards, as
    “Lamp”, “Lamp” and “Chair”, or “Lamp” and 2 more items. None if the
    other side has no cards (yet)."""
    other_role = "receiver" if game.role_of(user_id) == "initiator" else "initiator"
    ids = list(game.cards.get(other_role) or [])
    if not ids:
        return None
    by_id = {p["_id"]: p.get("post_title") for p in backend.posts_collection.find({"_id": {"$in": ids}}, {"post_title": 1})}
    titles = [q(by_id[i]) for i in ids if by_id.get(i)]
    if not titles:
        return None
    if len(titles) == 1:
        return titles[0]
    if len(titles) == 2:
        return f"{titles[0]} and {titles[1]}"
    return f"{titles[0]} and {len(titles) - 1} more items"


def trade_label(game, user_id, phase=None):
    """The trade, as this player knows it, for "…was declined" and the like.
    Before bartering it's about the post the trade is for: the offerer's
    "your offer on “Lamp”", the owner's "the offer on your “Lamp”" (with
    only questions so far, "trade" for "offer"). After, it's what this
    player would get: "your trade for “Chair”", or "your trade with Bob"
    when the other side has no cards."""
    phase = phase or game.phase
    if phase in BEFORE_BARTER:
        noun = "offer" if phase == "offer_pending" else "trade"
        target = q(post_title_of(game.target_post_id))
        if user_id == game.receiver_user_id:
            return f"the {noun} {'on' if noun == 'offer' else 'for'} your {target}"
        return f"your {noun} {'on' if noun == 'offer' else 'for'} {target}"
    items = receiving(game, user_id)
    return f"your trade for {items}" if items else f"your trade with {first_name_of(game.other_user(user_id))}"


def cap(text):
    return text[:1].upper() + text[1:]


def destination(game, user_id, phase=None):
    """Where this trade is, in the app, for this player. phase: the phase
    to place it by (a declined trade goes where its history is listed)."""
    phase = phase or game.phase
    data = {"gameId": str(game._id)}
    if phase == "barter":
        return {**data, "screen": "barter", "tab": "barter"}
    if phase in ("close", "agreed", "completed"):
        return {**data, "screen": "barter", "tab": "close"}
    if phase in BEFORE_BARTER and user_id == game.receiver_user_id:
        return {**data, "screen": "profile"}  # offers and questions on your posts
    return {**data, "screen": "barter", "tab": "open"}  # your offers and questions


def latest(game, kind):
    """The newest WHERE or WHEN proposal in the game."""
    return backend.trades_collection.find_one(
        {"game_id": game._id, "type": kind}, sort=[("created_at", -1), ("_id", -1)]
    )


def after_move(game, move, before_phase, before_turn):
    try:
        phase = game.phase
        actor_id = (move or {}).get("actor_id")
        if phase == "agreed" and before_phase != "agreed":
            _agreed(game, actor_id)
        elif phase == "declined" and before_phase != "declined":
            _declined(game, move, before_phase)
        elif phase in TURN_PHASES and (phase, game.turn_user_id) != (before_phase, before_turn):
            _your_turn(game, move, actor_id)
    except Exception:
        log.exception("Couldn't send trade notification")


def _your_turn(game, move, actor_id):
    to = game.turn_user_id
    if actor_id is None or actor_id == to:
        return
    move = move or {}
    name = first_name_of(actor_id)
    if game.phase == "offer_pending":
        body = f"{name} made an offer on your {q(post_title_of(game.target_post_id))}."
    elif move.get("type") == "query":
        # A question played as a turn: about one of this player's posts, if
        # it names one. Answering it comes before their move.
        message = short(((move.get("messages") or [{}])[0]).get("message", ""))
        about = move.get("post_name") or (post_title_of(move["target_post_id"]) if move.get("target_post_id") else "")
        body = f"{name} asked about your {q(about)}: {message}" if about else f"{name} asked: {message}"
    else:
        items = receiving(game, to)
        body = f"{name} made a move in your trade for {items}." if items else f"{name} made a move in your trade."
    notify_user(to, "Your turn", body, destination(game, to))


def _agreed(game, actor_id):
    where, when = latest(game, "where"), latest(game, "when")
    # The reminders work from the meetup time.
    if when and when.get("proposed_at"):
        backend.games_collection.update_one({"_id": game._id}, {"$set": {"meetup_at": when["proposed_at"]}})
    if actor_id is None:
        return
    to = game.other_user(actor_id)
    details = []
    if where and where.get("location_name"):
        details.append(f"at {where['location_name']}")
    if when and when.get("proposed_time"):
        details.append(when["proposed_time"])
    meet = f" Meet {', '.join(details)}." if details else ""
    items = receiving(game, to)
    deal = f"your trade for {items}" if items else "your trade"
    body = f"{first_name_of(actor_id)} accepted {deal}.{meet}"
    notify_user(to, "Trade agreed", body, destination(game, to))


def _declined(game, move, before_phase):
    move = move or {}
    reason, actor_id = move.get("reason"), move.get("actor_id")
    if reason == "blocked" or actor_id is None:
        return
    other = game.other_user(actor_id)
    name = first_name_of(actor_id)
    # Each player hears about the trade as they know it (trade_label): what
    # they'd have received, or before bartering, the post it was for.
    label = lambda who: trade_label(game, who, before_phase)  # noqa: E731
    # Declined offers are listed on the open tab (DECLINED OFFERS); trades
    # declined after bartering began, on the close tab (DECLINED TRADES).
    shown_in = before_phase if before_phase in BEFORE_BARTER else "close"
    where = lambda who: destination(game, who, shown_in)  # noqa: E731
    if reason == "turn_timeout":
        notify_user(actor_id, "Trade declined", f"Your turn ran out, so {label(actor_id)} was declined.", where(actor_id))
        notify_user(other, "Trade declined", f"{name}'s turn ran out, so {label(other)} was declined.", where(other))
    elif reason == "post_traded":
        traded = move.get("post_titles") or []
        if traded:
            verb = "was" if len(traded) == 1 else "were"
            body = f"{titles_list(traded)} {verb} traded in another deal, so your trade with {name} was declined."
        else:
            body = f"An item in {label(other)} was traded in another deal, so it was declined."
        notify_user(other, "Trade declined", body, where(other))
    elif reason == "account_deleted":
        notify_user(other, "Trade ended", f"{cap(label(other))} ended because the other member left Win-Win.", where(other))
    elif before_phase in BEFORE_BARTER and actor_id == game.initiator_user_id:
        # The offerer backing out before any bartering.
        what = "offer" if before_phase == "offer_pending" else "questions"
        notify_user(other, "Trade declined",
                    f"{name} withdrew their {what} on your {q(post_title_of(game.target_post_id))}.", where(other))
    else:
        notify_user(other, "Trade declined", f"{name} declined {label(other)}.", where(other))


# ── from the background check ────────────────────────────────────────────────

def turn_running_out(game, hours):
    to = game.turn_user_id
    # (Only bartering and settling turns are timed: offers don't run out.)
    span = f"{hours} {'hour' if hours == 1 else 'hours'}"
    body = f"Your turn in {trade_label(game, to)} ends in about {span}. Make a move, or the trade will be declined."
    notify_user(to, "Your turn is running out", body, destination(game, to))


def meetup_soon(game, minutes):
    place = (latest(game, "where") or {}).get("location_name")
    when = "in about an hour" if minutes >= 45 else f"in about {max(minutes, 1)} minutes"
    for me in (game.initiator_user_id, game.receiver_user_id):
        other = first_name_of(game.other_user(me))
        at = f" at {place}" if place else ""
        notify_user(me, "Trade coming up",
                    f"You're meeting {other} {when}{at}{for_items(receiving(game, me))}.",
                    destination(game, me))


def for_items(items):
    return f" for {items}" if items else ""


def review_nudge(game):
    reviewed = {t["actor_id"] for t in backend.trades_collection.find({"game_id": game._id, "type": "review"}, {"actor_id": 1})}
    for me in (game.initiator_user_id, game.receiver_user_id):
        if me in reviewed:
            continue
        notify_user(me, "How did it go?",
                    f"Leave a review for your trade with {first_name_of(game.other_user(me))} to finish it.",
                    destination(game, me))
