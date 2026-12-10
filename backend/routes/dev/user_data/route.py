from flask import jsonify, Blueprint
from helpers import server_error, current_user, get_uid_from_request, pass_through_errors, suspended_response

user_data_bp = Blueprint('user_data', __name__)

@user_data_bp.route('/dev/user_data', methods=['GET'], strict_slashes=False)
def get_user_data():
    try:
        uid, err = get_uid_from_request()
        if err: return err

        existing_user = current_user()
        # Signed in, but no profile yet (sign-up's second step never ran, or
        # a new database): the app asks for a name and calls create_user.
        if not existing_user:
            return jsonify({"error": "No profile yet", "noProfile": True}), 404
        if existing_user.get("banned"):
            return suspended_response()

        return jsonify(own_user_json(existing_user)), 200

    except pass_through_errors():

        raise

    except Exception:
        return server_error()


def own_user_json(user):
    """Your own user record as GET /dev/user_data sends it."""
    out = dict(user)
    out.pop("push_tokens", None)  # the server's business, not the app's
    out["_id"] = str(out["_id"])
    out["posts"] = [str(p) for p in out.get("posts", [])]
    # Ids of people you've blocked (ObjectIds can't be sent as JSON as is).
    if "blocked_user_ids" in out:
        out["blocked_user_ids"] = [str(i) for i in out["blocked_user_ids"]]
    return out
