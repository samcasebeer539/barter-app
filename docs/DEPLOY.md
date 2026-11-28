# Running the server for real users

The server is a Flask app run by **gunicorn** (a production web server) in
a container (`backend/Dockerfile`). Any host that runs containers works:
Render, Fly.io, Google Cloud Run, Railway, and so on. The host gives you an
`https://` address and handles the HTTPS certificate; the server itself
speaks plain HTTP behind it.

`python init.py` (Flask's own server) is for development only.

## 1. Settings (environment variables)

Set these in the host's dashboard. Nothing secret goes in the image.

| Variable | What it is |
| --- | --- |
| `MONGO_URI` | The Atlas connection string (`mongodb+srv://user:pass@…`). Or set `MONGO_DATABASE_USER` and `MONGO_DATABASE_PASSWORD` instead, as in `backend/.env`. |
| `MONGO_DB_NAME` | Which database to use. **Set it to `prod`** (or similar), so real users never share your `dev` data. Default `dev`. |
| `FIREBASE_CREDENTIALS_JSON` | The contents of `firebase-adminsdk.json` (the whole JSON). Or `FIREBASE_CREDENTIALS`, a path to the file, if the host lets you upload secret files. |
| `FIREBASE_STORAGE_BUCKET` | Your Storage bucket exactly as it appears in photo URLs (e.g. `your-app.firebasestorage.app`). Without it, every new photo is refused. |
| `TRUSTED_PROXIES` | `1` on almost every host: one proxy (the host's) sits in front. Lets rate limits see each user's real address. |
| `WEB_CONCURRENCY` | Worker processes. `2` is a good start on a small instance. |
| `RATELIMIT_STORAGE_URI` | Optional: `redis://…`. Rate-limit counts are kept per process otherwise, so with several workers or servers the limits are looser than written. |
| `LOG_LEVEL` | Optional: `INFO` (default) or `WARNING`. |
| `PORT` | Set by most hosts automatically. Default `8000`. |

## 2. Deploy

Point the host at this repository, with **`backend`** as the root
directory. It finds the `Dockerfile` there. (Hosts that don't use
Docker can use the `Procfile`: `gunicorn -c gunicorn.conf.py init:app`.)

- **Health check path:** `/health`. It answers 200 when the server is up and can reach MongoDB, and 503 when it can't.
- **Atlas → Network Access:** allow the host's outgoing IP addresses. If the host doesn't have fixed ones, allow `0.0.0.0/0`, and keep the database password long and random.
- **Atlas → Database access:** a database user for the server with read/write on the `prod` database only.

## 3. Point the app at it

Set `EXPO_PUBLIC_API_URL` to the host's `https://` address for release
builds. (iOS blocks plain `http://` addresses in release builds anyway.)

## 4. Once, on the new database

The server creates its indexes when it starts. The `migrate_*.py` scripts
are for data from before features existed; a fresh `prod` database
doesn't need them.

## What's in place

- **gunicorn** (`backend/gunicorn.conf.py`): 2 workers × 4 threads by default, 30-second request timeout, logs to the console.
- **Rate limits** (`backend/rate_limits.py`), each per signed-in user:
  - 120 requests a minute and 3000 an hour.
  - Tighter for new posts (30 an hour), questions and offers (60 an hour), and reports (20 an hour).
  - Sign-up is limited to 10 an hour per IP address.
  - Over a limit, the server answers 429 "Too many requests".
- **Requests over 1 MB** are refused before anything else. Photos go straight to Firebase, so nothing legitimate is that big.
- **Errors:** an unexpected error is logged in full on the server, and the app only gets "Something went wrong on our end".
- **CI** builds this image, runs it against a real MongoDB, and checks `/health`, that sign-in is required everywhere else, and the size limit.
