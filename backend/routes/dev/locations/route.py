from flask import jsonify, request, Blueprint
from backend import user_data_collection
from helpers import server_error, get_uid_from_request, current_user, text_too_long, pass_through_errors

locations_bp = Blueprint('locations', __name__)

@locations_bp.route('/dev/locations', methods=['GET'])
def get_my_locations():
    """Return the logged-in user's saved locations."""
    try:
        uid, err = get_uid_from_request()
        if err: return err

        user = current_user()
        if not user:
            return jsonify({"error": "User not found"}), 404

        return jsonify(user.get("locations", [])), 200

    except pass_through_errors():

        raise

    except Exception:
        return server_error()


@locations_bp.route('/dev/locations', methods=['PUT'])
def save_my_locations():
    """Replace the logged-in user's locations list entirely (max 3)."""
    try:
        uid, err = get_uid_from_request()
        if err: return err

        # request.json is None if Content-Type header is missing or body is empty
        data = request.get_json(silent=True)
        if data is None:
            return jsonify({"error": "Invalid or missing JSON body"}), 400

        locations = data.get("locations", [])

        if not isinstance(locations, list):
            return jsonify({"error": "locations must be an array"}), 400
        if len(locations) > 3:
            return jsonify({"error": "Maximum 3 locations allowed"}), 400

        # Validate required keys; default description to "" if omitted
        required_keys = {"id", "latitude", "longitude", "name"}
        for loc in locations:
            if not isinstance(loc, dict) or not required_keys.issubset(loc.keys()):
                return jsonify({"error": f"Each location requires: {required_keys}"}), 400
            coords_ok = all(isinstance(loc[k], (int, float)) and not isinstance(loc[k], bool)
                            for k in ("latitude", "longitude"))
            if not isinstance(loc["id"], str) or not coords_ok:
                return jsonify({"error": "A location needs a text id and number coordinates"}), 400
            loc.setdefault("description", "")
            err = text_too_long({"location_name": loc["name"], "location_description": loc["description"]})
            if err: return err

        user_data_collection.update_one(
            {"firebase_uid": uid},
            {"$set": {"locations": locations}}
        )
        return jsonify({"message": "Locations updated"}), 200

    except pass_through_errors():

        raise

    except Exception:
        return server_error()
