# End-to-end tests

Automated tests that drive the real app in an iPhone Simulator, against a
test server, using [Maestro](https://maestro.dev). They run on your Mac,
when you ask (see Running them).

## What they cover

`.maestro/main.yaml` runs these in order with one fresh account:

1. **Sign up**: names, email, password; refused until the 18+ / Terms box
   is ticked; "Check your email" appears, the test server marks the email
   verified (standing in for the emailed link), I'VE VERIFIED, and it lands
   on the feed.
2. **Ask a question** from the feed: QUERY on the wheel, type, send; the
   line says which item it's about.
3. **Make an offer** from the feed.
4. **The answer arrives**: the partner answers; the OPEN tab counts 02 and
   shows "Pat answered: …" under the question.
5. **Report and block**: report a post (Spam, skip details), block from the
   "Thanks" prompt; their posts leave the feed.
6. **Delete the account** from Settings; back at sign-in.

"Pat", the person you trade with, is made by the test server's test-only
API (`backend/routes/e2e/route.py`) at the start of each run and removed at
the end, along with the test account if a run stopped early.

Not covered (check these by hand on real phones): push notifications (they
don't reach the Simulator), photos from the camera roll, maps and location,
and the timed reminders.

## One-time setup

### 1. Make a token

Any long random string, e.g. from a terminal: `openssl rand -hex 32`. It
lets the tests use the test server's test-only API. Keep it private.

### 2. The test server (Render)

`render.yaml` now has a second service, **win-win-e2e**: the same server
code on Render's free plan, using its own database (`e2e`) in the same
Atlas cluster, so tests never touch real users' data.

1. In Render, open your Blueprint (the one that made `win-win-server`). It
   shows the new service waiting to be created; approve it.
2. Fill in its secret settings: `MONGO_URI`, `FIREBASE_CREDENTIALS_JSON` and
   `FIREBASE_STORAGE_BUCKET` (the same values as the real server), and
   `E2E_TOKEN` (the token from step 1). **Never** set `E2E_TOKEN` on the real
   server.
3. Note its address, e.g. `https://win-win-e2e.onrender.com`. Opening
   `<address>/health` should say ok (the first visit can take a minute: the
   free plan sleeps when idle).

If Atlas only lets in certain IP addresses (Network Access), add the new
service's outbound addresses too (Render shows them under the service's
Connect menu).

### 3. Expo

On expo.dev, in the project's **Environment variables**, environment
**development** (only these test builds use it):

| Name | Value | Visibility |
| --- | --- | --- |
| `EXPO_PUBLIC_API_URL` | the test server's address | Plain text |
| `EXPO_PUBLIC_FIREBASE_…` (all six) | same as production | Plain text |
| `E2E_API_URL` | the test server's address | Plain text |
| `E2E_TOKEN` | the token from step 1 | Secret |

Then, in the project's settings on expo.dev, connect it to the GitHub
repository (workflows run from the repo).

## Running them (on your Mac)

Needs Xcode (for the iPhone Simulator), Java 17+ and Maestro
(`curl -fsSL "https://get.maestro.mobile.dev" | bash`).

1. Build the test app and install it on the Simulator. Only needed when the
   app's code changes (flows, scripts and server changes don't need it):
   ```sh
   eas build --platform ios --profile e2e-test
   eas build:run --platform ios --latest --profile e2e-test
   ```
2. Run the flows:
   ```sh
   maestro test .maestro/main.yaml -e MAESTRO_E2E_API=https://win-win-e2e.onrender.com -e MAESTRO_E2E_TOKEN=<token>
   ```
   No slash at the end of the address. The first run after a while waits
   about a minute while the free test server wakes up.

`maestro studio` shows the screen and lets you try steps one at a time,
which helps when a step needs adjusting. A failed run leaves screenshots
and logs in `~/.maestro/tests/`.

`.eas/workflows/e2e-tests.yml` runs the same thing on Expo's servers, but
Expo's Maestro jobs need a paid plan.

Things that tripped the first runs, in case they come back:

- **The app talks to the wrong server**: `EXPO_PUBLIC_API_URL` in the
  Development environment on expo.dev must be the test server, then rebuild.
- **iOS's "Save Password?" prompt**: the sign-up flow taps Not Now. Or turn
  off AutoFill Passwords in the Simulator's Settings.
- **The keyboard covering a button**: flows close it (Return, or tapping a
  heading) before tapping what's under it.

## When something changes

The flows find things by their `testID` (e.g. `sign-up`, `feed-search`,
`wheel-button`, `confirm-arrow`) or their text. Renaming a button's text,
or removing a `testID`, can break a flow. The wheel repeats each action, so
only the row in view has the `wheel-button` / `wheel-next` ids.
