# Building the app for TestFlight and the App Store

Builds run on Expo's servers (EAS Build), so you don't need a Mac or Xcode.
The settings are in `app.json` (name, bundle ID `digital.samart.winwin`,
iPhone only) and `eas.json` (build profiles).

## One-time setup (can do now)

1. **Expo account:** sign up free at expo.dev.
2. **EAS command line tool:**
   ```sh
   npm install -g eas-cli
   eas login
   ```
3. **Link the project:** in the repo folder run `eas init`. It creates the
   project on expo.dev and adds its id to `app.json`. Commit that change.
4. **The app's settings for builds.** Your `.env` only exists on your
   computer, so release builds need the same values on expo.dev: the project's
   **Environment variables** page, environment **production** (and
   **preview** for test builds). Add:

   | Name | Value |
   | --- | --- |
   | `EXPO_PUBLIC_API_URL` | The Render server's `https://` address |
   | `EXPO_PUBLIC_FIREBASE_API_KEY` … `EXPO_PUBLIC_FIREBASE_APP_ID` | The six Firebase values from your `.env` |
   | `EXPO_PUBLIC_SENTRY_DSN` | The app's Sentry DSN |

   Set their visibility to **Plain text** or **Sensitive**, not **Secret**:
   `EXPO_PUBLIC_` values are built into the app, so secret ones can't be used.
   Or from the repo folder:
   `eas env:create --environment production --name EXPO_PUBLIC_API_URL --value https://… --visibility plaintext`

## Once Apple approves your developer account

1. **Build:**
   ```sh
   eas build --platform ios --profile production
   ```
   The first time, it asks you to sign in with your Apple ID and offers to
   register the bundle ID and make the certificates for you: say yes. The
   build number goes up by itself each time.
2. **Send it to TestFlight:**
   ```sh
   eas submit --platform ios --latest
   ```
   The first time, it creates the app in App Store Connect. The App Store
   name has to be unused by any other app; if "Win-Win" is taken you'll be
   asked for another (the name under the icon on phones stays "Win-Win").
3. In App Store Connect → TestFlight, add yourself as a tester and install
   it with the TestFlight app. Apple processes a new build for a few minutes
   to an hour before it shows up.

To try a build on your own iPhone without TestFlight, use
`eas build --platform ios --profile preview` (it asks to register the phone).

## Changing the version

The version people see (`1.0.0`) is `version` in `app.json`; bump it for
each App Store release. Build numbers are handled by EAS.
