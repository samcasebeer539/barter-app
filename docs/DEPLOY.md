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
| `TRUSTED_PROXIES` | `1` on almost every host: one proxy (the host's) sits in front. |
| `CLIENT_IP_HEADER` | Behind Cloudflare (Render is): `CF-Connecting-IP`, the header with each visitor's real address, for rate limits. Otherwise leave it unset. |
| `WEB_CONCURRENCY` | Worker processes. `2` is a good start on a small instance. |
| `RATELIMIT_STORAGE_URI` | Optional: `redis://…`. Rate-limit counts are kept per process otherwise, so with several workers or servers the limits are looser than written. |
| `SENTRY_DSN` | Optional: the server's Sentry project DSN (step 4). Off without it. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | The support Gmail address and an app password for it (Google account → Security → 2-Step Verification → App passwords). Every report is emailed to support so it's seen within the 24 hours the Terms promise. Reports are still saved without these, just not emailed. |
| `REPORTS_TO` | Optional: where report emails go. Default `winwin.app.support@gmail.com`. |
| `ADMIN_SECRET` | Signs the links in report emails that open the review page (remove a post, ban someone: [MODERATION.md](MODERATION.md)). Any long random string; the Blueprint has Render make one. Without it, report emails have no links. Changing it makes every link already sent stop working. |
| `APPLE_TEAM_ID` | Your Apple developer Team ID (`4N99H93357`), for the file that lets shared post links open in the app ([SHARING.md](SHARING.md)). In render.yaml. |
| `APP_STORE_URL` | Optional: the app's App Store page, for the "Get Win-Win" button on shared post pages. Add it once the app is listed. |
| `PUBLIC_URL` | Optional: the server's address, for those links. On Render it defaults to the service's own address. |
| `LOG_LEVEL` | Optional: `INFO` (default) or `WARNING`. |
| `PORT` | Set by most hosts automatically. Default `8000`. |

## 2. Deploy on Render

The repo has a Render Blueprint (`render.yaml`): one always-on web service
($7/month), built from `backend/Dockerfile`, health-checked at `/health`,
and redeployed whenever a commit's CI checks pass.

1. **Atlas: a database user for the server.** In Database Access, add a user
   (e.g. `win-win-server`) with a long random password and the role
   *Read and write to any database* (or, under custom roles, readWrite on
   `prod` only).
2. **Atlas: let Render connect.** In Network Access, add `0.0.0.0/0`.
   Render's cheaper plans don't have fixed outgoing addresses, so the
   password is what keeps the database closed.
3. **Region.** `render.yaml` puts the server in Virginia, next to the Atlas
   cluster (AWS us-east-1). If the cluster ever moves, change `region` to
   match before creating the service, because it can't be changed afterwards.
4. **Render: create the service.** Sign in with GitHub, then
   **New → Blueprint**. Pick this repo, and Render reads `render.yaml`.
   It asks for the three secret settings:
   - `MONGO_URI`: `mongodb+srv://win-win-server:PASSWORD@win-win.exml6ay.mongodb.net/?appName=Win-Win`.
     Use the user from step 1. URL-encode the password if it has symbols.
   - `FIREBASE_CREDENTIALS_JSON`: open `firebase-adminsdk.json` and paste its whole contents.
   - `FIREBASE_STORAGE_BUCKET`: the bucket name from your photo URLs (the part after `/v0/b/`).
5. **Render: wait for the first deploy.** It builds the image, starts it, and
   waits for `/health` to answer 200. If it never goes live, open the
   service's **Logs**:
   - "Could not reach Mongo Atlas" means Atlas access (step 2) or the URI.
   - A Firebase error means the pasted key.
6. **Check it:** open `https://<your-service>.onrender.com/health` in a
   browser. It should say `{"ok": true}`.

From then on, every push to `main` that touches `backend/` and passes CI
deploys by itself. **Manual Deploy** in the dashboard redeploys by hand.
To change a setting, use the service's **Environment** tab. Saving there
restarts the server.

## 3. Point the app at it

Set `EXPO_PUBLIC_API_URL` to the service's address (`https://<your-service>.onrender.com`,
or your own domain if you add one in Render's **Settings → Custom Domains**):

- **Trying it from your phone now:** put it in the app's `.env` and restart Expo.
- **Release builds:** set it where the build runs. With EAS Build, that's
  `eas env:create --name EXPO_PUBLIC_API_URL --value https://… --environment production`,
  or under `env` in `eas.json`.

iOS blocks plain `http://` addresses in release builds, so it must be the
`https://` one.

## 4. Crash and error reporting (Sentry)

Sentry tells you when the app crashes or the server hits an unexpected
error, with what went wrong and where. Both are wired up and stay off
until they're given a DSN (the address reports are sent to).

1. Sign up at [sentry.io](https://sentry.io) (the free plan is plenty to start).
2. Create two projects: **Flask** (the server) and **React Native** (the app).
   Each shows its **DSN** (`https://…@….ingest.sentry.io/…`). It isn't a
   secret: it can only send reports.
3. **Server:** in Render, add `SENTRY_DSN` = the Flask project's DSN to the
   service's Environment. It restarts and reports from then on, tagged
   with the commit.
4. **App:** add `EXPO_PUBLIC_SENTRY_DSN` = the React Native project's DSN to
   the app's `.env` (restart Expo with `-c`), and to the EAS build settings
   for release builds.

What's sent is kept private:

- **Sent:** the error and where it happened, the device and app version,
  and the account's id (a random Firebase id).
- **Never sent:** what people wrote (request bodies), sign-in tokens,
  cookies, IP addresses, search text, or the server's access-log lines.

Ordinary refusals aren't reported either: a "not your turn", being offline,
or the server saying no.

**Later, for release builds:** add the `@sentry/react-native/expo` plugin to
`app.json` (with your Sentry organization and project) and an
`SENTRY_AUTH_TOKEN` to EAS, so crash reports show your real code instead of
minified lines.

## 5. Once, on the new database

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
