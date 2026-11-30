"""This phone's push token (see push.py).

POST   /dev/push_token {token}  register it for the signed-in user. A phone
       belongs to one account at a time: it's removed from any other user
       first (someone signed out and a friend signed in on it).
DELETE /dev/push_token {token}  forget it (signing out on this phone).
"""
from flask import Blueprint, jsonify, request
from backend import user_data_collection
from helpers import get_uid_from_request, current_user
from push import is_push_token

push_token_bp = Blueprint("push_token", __name__)

MAX_TOKENS = 10  # phones per account; the oldest goes first


def _token_from_request():
    token = (request.json or {}).get("token")
    if not is_push_token(token):
        return None, (jsonify({"error": "Invalid push token"}), 400)
    return token, None


@push_token_bp.route("/dev/push_token", methods=["POST"])
def register_push_token():
    uid, err = get_uid_from_request()
    if err:
        return err
    user = current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    token, err = _token_from_request()
    if err:
        return err
    user_data_collection.update_many(
        {"_id": {"$ne": user["_id"]}, "push_tokens": token}, {"$pull": {"push_tokens": token}}
    )
    tokens = [t for t in user.get("push_tokens") or [] if t != token] + [token]
    user_data_collection.update_one({"_id": user["_id"]}, {"$set": {"push_tokens": tokens[-MAX_TOKENS:]}})
    return jsonify({"success": True}), 200


@push_token_bp.route("/dev/push_token", methods=["DELETE"])
def forget_push_token():
    uid, err = get_uid_from_request()
    if err:
        return err
    user = current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    token, err = _token_from_request()
    if err:
        return err
    user_data_collection.update_one({"_id": user["_id"]}, {"$pull": {"push_tokens": token}})
    return jsonify({"success": True}), 200
