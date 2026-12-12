from flask import jsonify, Blueprint, request
from backend import user_data_collection, posts_collection
from helpers import server_error, get_uid_from_request, serialize_post, public_user, blocked_ids_for, current_user, NOT_TRADED, pass_through_errors, object_id, is_unavailable

from routes.dev.feed.paging import posts_in_play_for

postId_bp = Blueprint('postId', __name__)

@postId_bp.route('/dev/feed/<post_id>', methods=['GET'])
def get_feed_profile(post_id):
    """A post's owner and their posts (the feed deck, and the deck a trade's
    ADD picks from). With ?hide_in_play=1 (the feed deck), posts in a trade
    you're in are left out, as the feed leaves them out; the tapped post is
    always kept."""
    try:
        uid, err = get_uid_from_request()
        if err: return err


        # Find the post
        post = posts_collection.find_one({"_id": object_id(post_id, "postId")})
        if not post:
            return jsonify({"error": "Post not found"}), 404
        if post.get("traded"):
            return jsonify({"error": "That item has already been traded"}), 404
        if is_unavailable(post):  # taken down after a report
            return jsonify({"error": "That item is no longer available"}), 404


        # Find the owner
        owner = user_data_collection.find_one({"_id": post["user_id"]})
        user = current_user()
        if not owner or owner.get("banned") or owner["_id"] in blocked_ids_for(user):
            return jsonify({"error": "User not found"}), 404

        # Get all of the owner's posts
        owner_posts = list(posts_collection.find({"user_id": post["user_id"], **NOT_TRADED}))
        if request.args.get("hide_in_play") == "1" and user:
            in_play = posts_in_play_for(user) - {post["_id"]}
            owner_posts = [p for p in owner_posts if p["_id"] not in in_play]
        owner_posts = [serialize_post(p) for p in owner_posts]

        return jsonify({
            "user": public_user(owner),
            "posts": owner_posts,
            "tapped_post_id": post_id,
            # Your own post (opened from a shared link): the app shows it on
            # your profile instead.
            "mine": bool(user and owner["_id"] == user["_id"]),
        }), 200

    except pass_through_errors():

        raise

    except Exception:
        return server_error()
