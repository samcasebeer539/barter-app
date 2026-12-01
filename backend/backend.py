from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pymongo.errors import PyMongoError

import json
import os
from dotenv import load_dotenv
from urllib.parse import quote_plus

import firebase_admin
from firebase_admin import credentials

# Get env details

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

def require_env(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing {name}. Add it to backend/.env")
    return value

# Settings come from environment variables: backend/.env on your computer,
# the host's settings in production (see docs/DEPLOY.md).

# Firebase: the service account key, as a file (FIREBASE_CREDENTIALS, a
# path; firebase-adminsdk.json at the repo root by default) or, for hosts
# that only take text settings, its contents (FIREBASE_CREDENTIALS_JSON).
def _firebase_credentials():
    raw = os.getenv("FIREBASE_CREDENTIALS_JSON")
    if raw:
        return credentials.Certificate(json.loads(raw))
    path = os.getenv("FIREBASE_CREDENTIALS") or os.path.join(BASE_DIR, "..", "firebase-adminsdk.json")
    if not os.path.exists(path):
        raise RuntimeError(
            "No Firebase key: set FIREBASE_CREDENTIALS_JSON to the key file's contents "
            "(on Render: the service's Environment settings), or put firebase-adminsdk.json "
            "at the repo root when running on your computer."
        )
    return credentials.Certificate(path)


cred = _firebase_credentials()

try:
    firebase_admin.get_app()
except ValueError:
    firebase_admin.initialize_app(cred, {'storageBucket': os.getenv("FIREBASE_STORAGE_BUCKET")
})

# Get MongoDB details

# MONGO_URI (the whole connection string), or the user and password for
# the Win-Win Atlas cluster.
uri = os.getenv("MONGO_URI")
if not uri:
    DATABASE_USER = quote_plus(require_env("MONGO_DATABASE_USER"))
    DATABASE_PASSWORD = quote_plus(require_env("MONGO_DATABASE_PASSWORD"))
    uri = f"mongodb+srv://{DATABASE_USER}:{DATABASE_PASSWORD}@win-win.exml6ay.mongodb.net/?appName=Win-Win"

client = MongoClient(uri, server_api=ServerApi('1'), serverSelectionTimeoutMS=10000)

try:
    client.admin.command("ping")
except PyMongoError as err:
    raise RuntimeError(
        "Could not reach Mongo Atlas. Please check your internet connection, that your current IP is allowed under Atlas > Network Access, and the credentials are accurate in backend/.env"
    ) from err

# Which database in the cluster: "dev" unless MONGO_DB_NAME says otherwise
# (use a separate one, e.g. "prod", for real users).
db = client[os.getenv("MONGO_DB_NAME", "dev")]
user_data_collection = db.user_data
posts_collection = db.posts
trades_collection = db.trades
games_collection = db.games
# Reports of users / posts, read by a person (in Atlas for now).
reports_collection = db.reports

# All indexes live in db_indexes.py (the tests build the same ones).
from db_indexes import create_indexes  # noqa: E402  (needs `db` above)
create_indexes(db)
