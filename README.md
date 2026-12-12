# Win-Win

A bartering app: post things you have, browse what people near you are
offering, and trade by playing turns on a shared deck of cards (ask, offer,
barter, agree where and when to meet). No money changes hands.

- **App:** React Native with Expo (SDK 58) and Expo Router, TypeScript. iPhone only.
- **Server:** Flask on MongoDB Atlas, with Firebase for sign-in and photo storage.
  Hosted on Render.
- **Notifications:** Expo push notifications, sent by the server.
- **Errors:** Sentry (app and server).

## Getting started

You need Node.js, Python 3.11+, and the [Expo Go](https://apps.apple.com/app/expo-go/id982107779)
app on your iPhone.

```bash
git clone https://github.com/samcasebeer539/barter-app.git
cd barter-app
npm install
```

### Settings

The app reads its settings from a `.env` file in the project folder (not
committed). Ask Sam for the values:

| Variable | What it is |
| --- | --- |
| `EXPO_PUBLIC_API_URL` | The server the app talks to: your local server (below) or the hosted one |
| `EXPO_PUBLIC_FIREBASE_*` | The Firebase project's web settings (API key, app ID, auth domain, sender ID, project ID, storage bucket) |
| `EXPO_PUBLIC_SENTRY_DSN` | Optional: reports app errors to Sentry |

The server reads `backend/.env`: the Atlas database user and password, and
the path to the Firebase admin credentials. Every server setting is listed
in [docs/DEPLOY.md](docs/DEPLOY.md).

### Run it

```bash
# The server (development only; production uses gunicorn, see docs/DEPLOY.md)
cd backend
pip install -r requirements.txt -r requirements-dev.txt
python init.py

# The app, in another terminal
npx expo start --tunnel        # add --clear if it acts up
```

Scan the QR code with your iPhone's camera to open it in Expo Go. Changes
reload on the phone as you save. Shake the phone for the developer menu.

## Project layout

```
app/              Screens (Expo Router: each file is a route)
  (auth)/         Log in / sign up, terms and privacy
  (tabs)/         Feed, Barter (open / barter / close tabs) and Profile
  settings.tsx    Settings
components/       Cards, decks, bars and the trade turn list
services/         Talking to the server (posts, profiles, trades, feed)
lib/              Firebase, the API client, push notifications, helpers
config/, styles/  Trade actions and wording, colours and fonts
tests/            The app's tests (Jest)
.maestro/         End-to-end tests (Maestro)

backend/
  init.py         The Flask app and its routes (routes/)
  models/         The trade game: phases, turns, cards
  push.py, trade_notices.py, turn_reminders.py
                  Notifications, and the every-5-minutes check for
                  expiring turns, meetup reminders and review nudges
  tests/          The server's tests (pytest)

docs/             Deploying, builds, E2E tests, release checklist, legal text
```

## Tests and checks

Every push runs these on GitHub (Actions), and the server redeploys on
Render once they pass.

```bash
npm test                   # app tests
npm run lint               # ESLint
npx tsc --noEmit           # type check
npm run format:check       # formatting

cd backend
python -m pytest           # server tests
ruff check .               # server lint
```

End-to-end tests drive the real app in the iOS simulator against a test
server. See [docs/E2E_TESTS.md](docs/E2E_TESTS.md).

## Code style

The app's code is indented with tabs and formatted by Prettier (settings in
`.prettierrc`; `.editorconfig` tells editors the same). The server's Python
keeps 4 spaces and is checked by Ruff.

- **Before each commit** a hook formats the files you're committing
  (`.husky/pre-commit`, set up by `npm install`), so they always pass the
  formatting check on GitHub.
- `npm run format` formats everything.
- To commit without the hook (rarely needed): `git commit --no-verify`.

## Builds and releases

Builds are made with EAS (Expo's build service):

```bash
# A TestFlight build, sent to App Store Connect when it's done
eas build --platform ios --profile production --auto-submit
```

Server-only changes don't need a new build. Changes to native settings
(`app.json`, new native packages) do; plain code changes can be tested in
Expo Go first.

- [docs/APP_BUILDS.md](docs/APP_BUILDS.md): builds, TestFlight and app settings
- [docs/DEPLOY.md](docs/DEPLOY.md): running the server on Render, and its settings
- [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md): what's left before the App Store
- [docs/SHARING.md](docs/SHARING.md): shared post links: the domain and its one-time setup
- [docs/MODERATION.md](docs/MODERATION.md): handling reports: removing posts and banning accounts
- [docs/APP_STORE_LISTING.md](docs/APP_STORE_LISTING.md): every App Store Connect field, with drafts to paste
- [docs/terms.md](docs/terms.md), [docs/privacy.md](docs/privacy.md): the legal text, published at
  [samcasebeer539.github.io/barter-app](https://samcasebeer539.github.io/barter-app/privacy/)
