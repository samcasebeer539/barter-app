# Sharing posts

The share button on a post card (next to the arrows) opens the iOS share
sheet with a link like:

    https://winwin.samart.digital/p/<post id>

- **With Win-Win installed**, tapping the link opens the post's deck in the
  app (your own post opens your profile; a post that's gone says so).
- **Without it**, the link opens a page showing the post's photo, title,
  description and the poster's first name, with **Open in Win-Win** and,
  once the app is listed, **Get Win-Win**. Messages and other apps show a
  preview (photo and title).
- Nothing private is on the page: no location, last name or contact
  details. Traded, removed, or banned users' posts show "No longer
  available".

Signed out, the app asks you to log in and the link is dropped.

## One-time setup

### 1. Point the domain at the server

`winwin.samart.digital` has to reach the production server on Render.

1. **Render** → win-win-server → Settings → Custom Domains → **Add Custom
   Domain**: `winwin.samart.digital`. Render shows the DNS record to add.
2. **Your DNS provider** (wherever samart.digital is managed): add a
   **CNAME** record, name `winwin`, value `win-win-server.onrender.com` (or
   whatever Render shows).
3. Back in Render, wait for it to say **Verified** and issue the certificate
   (minutes to an hour).

Check: https://winwin.samart.digital/.well-known/apple-app-site-association
should show a small JSON file mentioning `4N99H93357.digital.samart.winwin`.

### 2. A new build

app.json's `ios.associatedDomains` (`applinks:winwin.samart.digital`) is
part of the app's signing, so links only open the app in builds made after
it was added. EAS turns on the Associated Domains capability for the app
ID by itself on the next build.

### 3. Once the app is on the App Store

Set `APP_STORE_URL` on the server (Render → Environment), e.g.
`https://apps.apple.com/app/id1234567890`, to show the **Get Win-Win** button.

## Changing the address

Links people have shared keep the address they were made with, so change it
only before launch. It's in three places: `SHARE_HOST` in `lib/share.ts`,
`ios.associatedDomains` in `app.json`, and the custom domain on Render.

## Testing

- The page: open a link in Safari on a computer (desktop browsers never
  open the app).
- Opening the app: paste a link into Notes or Messages on an iPhone with a
  build that has the domain, and tap it. (Typing it into Safari's address
  bar opens the page: iOS only hands taps on links to the app.)
- Expo Go can't open these links (they're tied to the real app's ID). To
  check the in-app part there, open `exp://<your dev server>/--/p/<post id>`
  (the address `npx expo start` shows, with `/--/p/<post id>` added).
