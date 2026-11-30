# End-to-end tests

Automated tests that drive the real app in an iPhone Simulator, against a
test server, using [Maestro](https://maestro.dev). They run in the cloud on
Expo's servers (EAS Workflows), only when you ask.

## What they cover

`.maestro/main.yaml` runs these in order with one fresh account:

1. **Sign up**: names, email, password; refused until the 18+ / Terms box
   is ticked; lands on the feed.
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

## Running them

From the repo folder:

```sh
eas workflow:run .eas/workflows/e2e-tests.yml
```

It builds the app for the Simulator (about 15 minutes), then runs the
flows. Results, with a screen recording of each run, are on expo.dev under
the project's **Workflows**. Each run uses build credits, so it isn't run
automatically on every push.

To run them on your Mac instead: install Maestro
(`curl -fsSL "https://get.maestro.mobile.dev" | bash`), build once with
`eas build --platform ios --profile e2e-test` and install it on a Simulator,
then:

```sh
maestro test .maestro/main.yaml -e MAESTRO_E2E_API=https://win-win-e2e.onrender.com -e MAESTRO_E2E_TOKEN=<token>
```

`maestro studio` shows the screen and lets you try steps one at a time,
which helps when a step needs adjusting.

## When something changes

The flows find things by their `testID` (e.g. `sign-up`, `feed-search`,
`wheel-button`, `confirm-arrow`) or their text. Renaming a button's text,
or removing a `testID`, can break a flow. The wheel repeats each action, so
only the row in view has the `wheel-button` / `wheel-next` ids.
