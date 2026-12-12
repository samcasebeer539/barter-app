# Before releasing to the App Store

Things in the code that are deliberately unfinished until release.

- [x] **Support email:** winwin.app.support@gmail.com (forwards to Sam), in
      `config/legal.json`. To change it, edit it there and run
      `npm run legal:export`.
- [x] **Terms and Privacy Policy reviewed and rewritten** (version 2,
      `config/legal.json`): line-by-line audit against what the app does,
      Apple's rules for apps with user content, and California law. Not a
      lawyer's review; get one if the app grows or takes money. When you
      change them in a way people should agree to again, bump `version` (the
      server refuses sign-ups that agreed to an older one) and
      `effectiveDate`, then run `npm run legal:export`. Accounts made before
      version 2 never ticked the box; they're all test accounts, so delete
      them before launch rather than asking them to re-accept.
- [ ] **Privacy Policy URL:** published by GitHub Pages
      (`.github/workflows/legal-pages.yml`) at
      https://samcasebeer539.github.io/barter-app/privacy/ (Terms at
      `/terms/`). It republishes whenever `config/legal.json` changes. Enter
      the privacy URL in App Store Connect.
- [ ] **Push notifications key:** before the next iOS build, run
      `eas credentials --platform ios`, choose the production build profile,
      then Push Notifications: set up a key (let EAS make it). Or say yes
      when `eas build` offers to set up push notifications.
- [ ] **App Store privacy answers** ("nutrition label") should match the
      Privacy Policy: name, email, phone (optional), photos, user content
      (posts, messages, reviews, saved meeting spots), crash data (Sentry), and a device ID for notifications (the push token).
      Device location stays on the phone, so it isn't "collected".
- [ ] **Age rating:** the Terms say 18+; set the App Store age rating to match.
- [x] **Report emails:** `SMTP_USERNAME` and `SMTP_PASSWORD` (a Gmail app
      password for the support account) set in Render; a test report
      arrived. The Terms promise to act within 24 hours.
- [ ] **Shared post links:** `winwin.samart.digital` pointed at the server
      (docs/SHARING.md), then a build, then tap a shared link on a phone.
- [ ] **Report review links:** `ADMIN_SECRET` set on the server (render.yaml
      makes one when the Blueprint syncs; otherwise add it by hand), then
      send a test report and open its links (docs/MODERATION.md). Two-step
      sign-in on the support Gmail, since its inbox holds the links.
- [ ] **App Review notes:** say the app has user content with an agreement
      to the Terms at sign-up, a filter for objectionable text, reporting of
      users and posts, blocking, and reports emailed to support.
- [ ] **`FIREBASE_STORAGE_BUCKET` is set on the server**, exactly as it appears
      in photo URLs (the part after `/v0/b/`, e.g. `your-app.firebasestorage.app`).
      The server only accepts photos from that bucket, so without it every
      new photo upload is refused.
- [ ] **Deploy the server** (docs/DEPLOY.md): a `prod` database
      (`MONGO_DB_NAME`), the Firebase key and storage bucket as settings,
      `TRUSTED_PROXIES=1`, the `/health` check, and Atlas network access.
- [x] **EAS set up** (docs/APP_BUILDS.md): `eas init`, and the app's
      `EXPO_PUBLIC_` settings (server address, Firebase, Sentry) added on
      expo.dev for the production environment.
- [ ] **App icon:** `assets/images/icon.png` is a placeholder. Replace it with
      the real one: 1024×1024 PNG, square corners (iOS rounds them), no
      transparency.
- [ ] **Sentry** (docs/DEPLOY.md step 4): the server's DSN in Render, the
      app's in EAS. For readable crash reports, add the Sentry Expo plugin
      and an auth token to EAS builds.
