# Handling reports

Every report in the app (the ! on a post, or on a profile) is saved and
emailed to the support inbox. The Terms promise action within 24 hours
(Apple checks for this, guideline 1.2).

## From the email

Each report email shows the reason, the reporter's note, and for a post
its title, description and first photo. At the bottom:

**Review the report · Remove "Lamp" · Ban Bob · Dismiss**

Any of them opens the review page. **Nothing happens until you press a
button on that page** (email apps open links by themselves to scan them).
The page shows:

- the report: reason, note, who sent it and when, and what's been done
- the post as people see it: title, description, every photo
- the person reported: profile, rating, every post, and how many other
  reports there have been about them
- what the reporter and the reported person said to each other in trades

Links work for 7 days and only for their own report. Anyone who can read
the support inbox can use them, so keep two-step sign-in on that account.

## What the buttons do

| Button | What happens | Undo |
| --- | --- | --- |
| **Remove post** | Hidden from the feed, search, profiles, and anyone opening it from an old screen; can't join a trade. Its trades end as an ordinary decline by the owner ("Bob declined your offer on "Lamp""), so nobody learns a report led to it. The owner isn't told. Photos are kept. | **Restore post** brings it back (ended trades stay ended). |
| **Ban** | Their sign-in is disabled and they're signed out; the server refuses them at once, and the app says the account is suspended and to contact support. Their posts and profile disappear. Their trades end as if they'd left ("…ended because the other member left Win-Win"). Reviews they wrote stay. | **Unban** lets them sign in and brings back their posts (except any removed on their own). Ended trades stay ended. |
| **Dismiss** | Marks the report handled. Nothing else changes. | — |

Every action is recorded on the report (`actions`, with times) and its
`status` becomes `actioned` or `dismissed` (Atlas: `reports` collection).

## Without the links

If `ADMIN_SECRET` isn't set (docs/DEPLOY.md), emails have no links. By
hand: in Atlas, set `removed: true` on a post to hide it, or in Firebase
(Authentication → Users → ⋮ → Disable account) and Atlas (`banned: true`
on the user in `user_data`, which makes the server refuse them) to ban
someone. That leaves their posts up and their trades running, so use the
links when you can.
