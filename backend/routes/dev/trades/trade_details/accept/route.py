from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, jsonify
from backend import trades_collection
from helpers import get_uid_from_request, current_user, object_id
from models.game import Game, GameConflictError, NotYourTurnError

trades_detail_accept_bp = Blueprint("trades_detail_accept", __name__)

# Agreeing to a meetup needs it still this far off (the app hides ACCEPT
# for a time closer than this: config/limits.ts MEETUP_MIN_LEAD_HOURS).
MEETUP_MIN_LEAD = timedelta(hours=2)


def _latest(game_id, kind):
    """The newest WHERE or WHEN in the game: a newer proposal replaces older ones."""
    return trades_collection.find_one({"game_id": game_id, "type": kind}, sort=[("created_at", -1), ("_id", -1)])


@trades_detail_accept_bp.route("/dev/trades/trade_details/accept", methods=["POST"])
def accept_trade():
    """*accept: once both players have accepted, the game moves to the next
    phase. A single accept just passes the turn to the other player."""
    uid, err = get_uid_from_request()
    if err:
        return err

    user = current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.json or {}
    game_id = data.get("gameId")
    if not game_id:
        return jsonify({"error": "Missing gameId"}), 400

    game = Game.get(object_id(game_id, "gameId"))
    if not game:
        return jsonify({"error": "Game not found"}), 404

    if not game.is_participant(user["_id"]):
        return jsonify({"error": "Unauthorized"}), 403

    if game.expire_if_overdue():
        return jsonify({"error": "Turn time ran out; the trade was declined"}), 409

    # In close, ACCEPT agrees to the meetup, so there must be a place and a
    # time on the table.
    accepting_in_close = game.phase == "close"
    if accepting_in_close:
        where, when = _latest(game._id, "where"), _latest(game._id, "when")
        if not (where and when):
            return jsonify({"error": "Propose a place and a time before accepting"}), 400
        # A time can go by while the deal goes back and forth. (Times saved
        # before proposed_at existed can't be checked.)
        at = when.get("proposed_at")
        if at is not None:
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)  # Mongo hands back naive UTC
            if at < datetime.now(timezone.utc) + MEETUP_MIN_LEAD:
                return jsonify({"error": "That meetup time has passed or is too soon. Propose a new time with WHEN."}), 409

    try:
        advanced = game.accept(user["_id"])
    except NotYourTurnError:
        return jsonify({"error": "Not your turn"}), 403
    except ValueError:
        return jsonify({"error": "Value error"}), 400

    # Deal is final: its posts are spoken for. They're claimed before the
    # deal is saved, so if another deal with one of the same posts agreed a
    # moment ago, this one is refused rather than both going through.
    agreeing = advanced and game.phase == "agreed"
    if agreeing and not game.claim_cards():
        return jsonify({"error": "One of these items was just traded in another deal"}), 409
    try:
        game.save_move({
            "game_id": game._id,
            "type": "accept",
            # The close-phase ACCEPT (agreeing to the meetup), vs. barter's *ACCEPT.
            "final": accepting_in_close,
            "actor_id": user["_id"],
            "created_at": datetime.now(timezone.utc),
            "messages": [],
        })
    except GameConflictError:
        if agreeing:
            game.release_cards()
        raise

    # Every other trade or offer involving those posts is declined.
    if agreeing:
        game.decline_others_with_posts()

    return jsonify({
        "success": True,
        "gameId": str(game._id),
        "phase": game.phase,
        "advanced": advanced,
        "accepts": game.accepts,
    }), 200
