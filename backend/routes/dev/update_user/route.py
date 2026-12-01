from flask import jsonify, request, Blueprint
from backend import user_data_collection
from helpers import (server_error, get_uid_from_request, text_too_long, pass_through_errors,
                     storage_path, is_own_profile_photo, profile_photo_prefix, delete_storage_files)

update_user_bp = Blueprint('update_user', __name__)

@update_user_bp.route('/dev/update_user', methods=['PATCH'])
def update_user():
    try:
        uid, err = get_uid_from_request()
        if err: return err

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Expected a JSON object"}), 400
        allowed_fields = {'pronouns', 'bio', 'phone', 'profile_photo', 'email_visible', 'phone_visible', 'is_location_allowed', 'is_notifications_allowed'}
        update = {k: v for k, v in data.items() if k in allowed_fields}

        if not update:
            return jsonify({"error": "No valid fields to update"}), 400
        # Yes/no settings are true or false, nothing else (anything else would
        # count as "yes": a non-empty email_visible would show your email).
        for key in ("email_visible", "phone_visible", "is_location_allowed", "is_notifications_allowed"):
            if key in update and not isinstance(update[key], bool):
                return jsonify({"error": f"{key} must be true or false"}), 400
        err = text_too_long({k: update[k] for k in ("bio", "pronouns", "phone") if k in update})
        if err: return err
        # Your own upload, or "" / null for no photo. The profile screen sends
        # the photo you already have with every save, so that's left alone.
        photo = update.get("profile_photo")
        if "profile_photo" in update:
            current = (user_data_collection.find_one({"firebase_uid": uid}, {"profile_photo": 1}) or {}).get("profile_photo")
            if photo == current:
                del update["profile_photo"]
            elif photo not in ("", None) and not is_own_profile_photo(photo, uid):
                return jsonify({"error": "profile_photo must be your uploaded profile photo"}), 400
        if not update:
            return jsonify({"message": "Updated"}), 200

        user_data_collection.update_one({"firebase_uid": uid}, {"$set": update})

        # An old photo saved with another extension (.png before, .jpg now)
        # would otherwise stay in Storage forever.
        if "profile_photo" in update:
            delete_storage_files(profile_photo_prefix(uid), keep={storage_path(photo)} if photo else set())
        return jsonify({"message": "Updated"}), 200

    except pass_through_errors():

        raise

    except Exception:
        return server_error()
