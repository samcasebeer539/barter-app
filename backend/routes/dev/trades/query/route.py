from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from bson import ObjectId
from backend import posts_collection, trades_collection, games_collection
from helpers import get_uid_from_request, serialize_post, serialize_trade, current_user, blocked_ids_for, text_too_long, game_histories, object_id, text_arg
from models.game import Game, NotYourTurnError
from rate_limits import limiter, MESSAGES
from push import notify_question

trades_query_bp = Blueprint("trades_query", __name__)

def open_queries_for(user):
    """QUERIES deck: your questions in games that haven't reached barter,
    including ones you asked someone who made an offer on your post."""
    visible_game_ids = [
        g["_id"] for g in games_collection.find(
            {
                "$or": [{"initiator_user_id": user["_id"]}, {"receiver_user_id": user["_id"]}],
                "phase": {"$in": ["open", "offer_pending"]},
            },
            {"_id": 1}
        )
    ]

    queries = list(
        trades_collection.find({
            "actor_id": user["_id"],
            "type": "query",
            "game_id": {"$in": visible_game_ids},
        })
    )

    # All the target posts in one query.
    posts = {p["_id"]: p for p in posts_collection.find(
        {"_id": {"$in": [ObjectId(q["target_post_id"]) for q in queries]}})}
    # Each card shows its game's whole history.
    histories = game_histories({q["game_id"] for q in queries}, user)
    out = []
    for q in queries:
        post = posts.get(ObjectId(q["target_post_id"]))
        item = serialize_trade(q)
        if post:
            item["post"] = serialize_post(post)
        item.update(histories.get(q["game_id"], {}))
        out.append(item)
    return out


@trades_query_bp.route("/dev/trades/query", methods=["POST"])
@limiter.limit(MESSAGES)
def create_query():
    uid, err = get_uid_from_request()
    if err:
        return err

    user = current_user()

    data = request.json or {}

    # Inside an existing game (the trade deck): ask the other player.
    if data.get("gameId"):
        return _query_in_game(user, data)

    target_post_id = data.get("targetPostId")
    message = data.get("message")

    if not target_post_id or not message:
        return jsonify({"error": "Missing fields"}), 400
    err = text_too_long({"message": message})
    if err:
        return err

    target_post_id = object_id(target_post_id, "targetPostId")
    target_post = posts_collection.find_one({"_id": target_post_id})

    if not target_post:
        return jsonify({"error": "Post not found"}), 404
    if target_post["user_id"] == user["_id"]:
        return jsonify({"error": "You can't ask about your own post"}), 400
    if target_post["user_id"] in blocked_ids_for(user):
        return jsonify({"error": "You can't message this user"}), 403
    # Traded posts are only on their owner's profile; a stale feed could
    # still have one.
    if target_post.get("traded") or Game.traded_post_ids([target_post_id]):
        return jsonify({"error": "That item has already been traded"}), 409
    if Game.taken_down_post_ids([target_post_id]):
        return jsonify({"error": "That item is no longer available"}), 404

    game = Game.get_or_create(
        initiator_id=user["_id"],
        receiver_id=target_post["user_id"],
        target_post_id=target_post_id,
    )

    # Once a game is past the offer stage, questions are turns: send them
    # through the in-game path so they're turn-gated and lock the other
    # player's turn until answered, wherever in the app they were asked.
    if game.phase in Game.TURN_ENFORCED_PHASES:
        return _query_in_game(user, {
            "gameId": str(game._id),
            "message": message,
            "targetPostId": str(target_post_id),
        })

    trade = {
        "game_id": game._id,
        "type": "query",
        "actor_id": user["_id"],
        "target_post_id": target_post_id,
        "post_name": target_post.get("post_title", ""),  # shown even if the post goes
        "created_at": datetime.now(timezone.utc),
        "messages": [
            {
                "sender_id": user["_id"],
                "message": message,
                "created_at": datetime.now(timezone.utc),
            }
        ],
    }

    result = trades_collection.insert_one(trade)
    notify_question(game, user["_id"], target_post_id, message)

    return jsonify({
        "success": True,
        "tradeId": str(result.inserted_id),
        "gameId": str(game._id),
    }), 201


def _title(post_id):
    """A post's title, or "" (no post, or it's gone)."""
    if not post_id:
        return ""
    post = posts_collection.find_one({"_id": post_id}, {"post_title": 1})
    return (post or {}).get("post_title", "")


def _query_in_game(user, data):
    """A query played as a turn in barter/close: it's turn-gated, and passes
    the turn so the other player can respond. targetPostId is optional and,
    if given, must be one of the other player's cards in this game."""
    message = text_arg(data, "message").strip()
    if not message:
        return jsonify({"error": "Missing message"}), 400
    err = text_too_long({"message": message})
    if err:
        return err

    game = Game.get(object_id(data.get("gameId"), "gameId"))
    if not game:
        return jsonify({"error": "Game not found"}), 404
    if not game.is_participant(user["_id"]):
        return jsonify({"error": "Unauthorized"}), 403
    if game.other_user(user["_id"]) in blocked_ids_for(user):
        return jsonify({"error": "You can't message this user"}), 403
    if game.expire_if_overdue():
        return jsonify({"error": "Turn time ran out; the trade was declined"}), 409

    if game.phase not in Game.TURN_ENFORCED_PHASES:
        return _query_before_barter(user, game, message, data.get("targetPostId"))

    target_post_id = None
    if data.get("targetPostId"):
        target_post_id = object_id(data.get("targetPostId"), "targetPostId")
        my_cards = game.cards[game.role_of(user["_id"])]
        if target_post_id not in game.post_ids() or target_post_id in my_cards:
            return jsonify({"error": "That post isn't one of the other player's cards in this trade"}), 400

    try:
        game.apply_transition(
            "query",
            next_turn_user_id=game.other_user(user["_id"]),
            actor_id=user["_id"],
        )
    except NotYourTurnError:
        return jsonify({"error": "It is not your turn"}), 403
    except ValueError:
        return jsonify({"error": "Invalid Value"}), 400

    now = datetime.now(timezone.utc)
    move_id = game.save_move({
        "game_id": game._id,
        "type": "query",
        "actor_id": user["_id"],
        "target_post_id": target_post_id,
        "post_name": _title(target_post_id),
        "in_turn": True,  # the other player must answer before their turn begins
        "created_at": now,
        "messages": [{"sender_id": user["_id"], "message": message, "created_at": now}],
    })

    return jsonify({
        "success": True,
        "tradeId": str(move_id),
        "gameId": str(game._id),
    }), 201


def _query_before_barter(user, game, message, target_post_id):
    """A question in a game that hasn't reached barter yet, e.g. the post
    owner asking someone who made an offer (profile deck). It must be about
    one of the other player's posts. Not a turn: it doesn't pass the turn or
    lock anyone's turn, like the offerer's own questions before barter."""
    try:
        game.next_phase("query")
    except ValueError:
        return jsonify({"error": "value error"}), 400
    if not target_post_id:
        return jsonify({"error": "Pick one of their posts to ask about"}), 400
    target_post_id = object_id(target_post_id, "targetPostId")
    post = posts_collection.find_one({"_id": target_post_id}, {"user_id": 1, "post_title": 1})
    if not post or post.get("user_id") != game.other_user(user["_id"]):
        return jsonify({"error": "That post isn't one of the other player's"}), 400

    now = datetime.now(timezone.utc)
    result = trades_collection.insert_one({
        "game_id": game._id,
        "type": "query",
        "actor_id": user["_id"],
        "target_post_id": target_post_id,
        "post_name": post.get("post_title", ""),
        "created_at": now,
        "messages": [{"sender_id": user["_id"], "message": message, "created_at": now}],
    })
    notify_question(game, user["_id"], target_post_id, message)
    return jsonify({
        "success": True,
        "tradeId": str(result.inserted_id),
        "gameId": str(game._id),
    }), 201
