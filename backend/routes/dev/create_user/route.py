from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError
from flask import jsonify, request, Blueprint
from backend import user_data_collection
from helpers import server_error, current_user, current_token, text_too_long, pass_through_errors, TERMS_VERSION, text_arg, bad_request
from rate_limits import limiter, SIGN_UP, by_ip

create_user_bp = Blueprint('create_user', __name__)

@create_user_bp.route('/dev/create_user', methods=['POST'])
@limiter.limit(SIGN_UP, key_func=by_ip)
def create_user():
    try:
        decoded_token = current_token()
        if decoded_token is None:
            return jsonify({"error": "Missing token"}), 401
        uid = decoded_token['uid']
        email = decoded_token['email']

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            bad_request("Expected a JSON object")
        first_name = " ".join(text_arg(data, "firstName").split())
        last_name = " ".join(text_arg(data, "lastName").split())

        if not first_name or not last_name:
            return jsonify({"error": "Missing name fields"}), 400
        # Agreeing to the current Terms and Privacy Policy (and confirming
        # you're 18 or older) is part of signing up. When and to which
        # version is kept with the account.
        accepted = data.get("acceptedTermsVersion")
        if not isinstance(accepted, int) or isinstance(accepted, bool) or accepted < TERMS_VERSION:
            return jsonify({"error": "Please confirm you're 18 or older and agree to the Terms and Privacy Policy"}), 400
        err = text_too_long({"first_name": first_name, "last_name": last_name})
        if err: return err

        existing_user = current_user()
        if existing_user:
            return jsonify({"message": "User already exists"}), 200

        new_user_data = {
            "firebase_uid": uid,
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "phone": "",
            "bio": "",
            "profile_photo": "",
            "pronouns": "",
            "posts": [],
            "location": None,
            "email_visible": False,
            "phone_visible": False,
            "terms_version": TERMS_VERSION,
            "terms_accepted_at": datetime.now(timezone.utc),
        }

        try:
            result = user_data_collection.insert_one(new_user_data)
        except DuplicateKeyError:
            return jsonify({"message": "User already exists"}), 200
        new_user_data["_id"] = str(result.inserted_id)

        return jsonify({"message": "User created", "User": new_user_data}), 201
    except pass_through_errors():
        raise
    except Exception:
        return server_error()
