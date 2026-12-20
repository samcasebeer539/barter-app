# App Store listing

Everything App Store Connect asks for, with what to put in each field. The
drafts are ready to paste; the limits are Apple's, and every draft fits.
Fields marked **(required)** block submission until they're filled.

## App Information

(App Store Connect → your app → General → App Information)

| Field | Limit | What to put |
| --- | --- | --- |
| **Name** (required) | 30 | `Win-Win: The Trading Game` (25) |
| **Subtitle** | 30 | `Turn-based local bartering` (29) |
| **Primary category** (required) |  | Lifestyle |
| **Secondary category** |  | Shopping |
| **Privacy Policy URL** (required) |  | https://samcasebeer539.github.io/barter-app/privacy/ |
| **Content rights** (required) |  | "No, it does not contain, show, or access third-party content." (People post their own photos and text, which Apple counts as user content, not third-party content.) |
| **Age rating** (required) |  | See [Age rating](#age-rating) |

## Version page

(iOS App → 1.0 Prepare for Submission)

### Promotional text

Limit 170. Shown above the description, and can be changed any time without
a new build.

> Got stuff you don't use? Trade it for something you will. Post an item, find trades near you, and work out a fair deal, no money needed.

(154)

### Description (required)

Limit 4,000. Only the first few lines show before "more", so they carry the
pitch.

> Win-Win is a bartering app: trade what you have for what you want, with people near you, without spending money.
>
> Post the things you're ready to part with, browse what others are offering nearby, and make an offer. Then work out the deal together, turn by turn, until it's fair for both of you. That's a win-win.
>
> HOW IT WORKS
> • Create trading cards: a few photos, a title and a description.
> • Browse: search through the feed and user decks to see what people near you are offering, or search for something specific.
> • Open a game: play QUERY to ask about an item or OFFER to let the owner know you're interested. 
> • Barter: select an item or items from an offerer's deck and play BARTER to initiate negotiations. 
> • Play: take turns by playing actions (QUERY, ADD, REMOVE, STALL) until both players *ACCEPT a fair deal, or DECLINE to leave the game.
> • Close: continue turns until both players ACCEPT a time and location (WHEN and WHERE) for the trade, and get a reminder before you go.
> • Review: REVIEW the trade afterwards, so the community knows who to trust.
>
> TRADING, NOT SELLING
> There are no prices and no payments. Every deal is a trade, so both players walk away with something they want.
>
> SAFETY FIRST
> • Meet at public "safe exchange" spots you choose, never your home.
> • See people's ratings and reviews before you trade.
> • Report posts or people, and block anyone you don't want to hear from.
> • Your email and phone number stay hidden unless you choose to show them.
>
> NOTIFICATIONS THAT MATTER
> Get told when it's your turn, when someone answers your question, when a deal is agreed, and before your meetup. Nothing else.
>
> Win-Win is for people 18 and over.

### Keywords (required)

Limit 100, comma-separated, no spaces needed. Words already in the name or
subtitle ("win", "barter", "trade", "swap", "stuff", "people", "nearby")
count automatically, so they aren't repeated here.

```
exchange,trading,swapping,secondhand,used,thrift,marketplace,local,neighbor,community,free,items
```

(96)

### URLs and copyright

| Field | What to put |
| --- | --- |
| **Support URL** (required) | https://samcasebeer539.github.io/barter-app/ (links the policies and the support email) |
| **Marketing URL** | Optional. Leave blank, or https://samart.digital |
| **Copyright** (required) | `2026 Samuel Casebeer and Jay Wilson` |
| **Version** | `1.0.0` (from app.json) |
| **What's New** | Not shown for the first version |

### Screenshots (required)

At least one set for the 6.9" iPhone size (1320 × 2868 or 1290 × 2796).
Apple scales them for smaller phones. Up to 10; 3 to 5 is plenty.
Suggested captions, one idea per screenshot:

1. **Explore** – Find what people near you are offering
2. **Offer** – See something you like? Make an offer
3. **Barter** – Take turns until the deal works for both of you
4. **Meet** – Pick a safe spot and a time, then swap

Use your own photos and items only: no brand logos, characters or other
people's artwork, and no real people's faces you don't have permission to use.

## App Review Information

Only Apple's reviewers see this.

| Field | What to put |
| --- | --- |
| **Sign-in required** | Yes |
| **User name / Password** | The demo account (see [Demo accounts](#demo-accounts)) |
| **Contact** | Your first and last name, phone number, and winwin.app.support@gmail.com |
| **Notes** | Below |

### Notes for the reviewer

> Win-Win is a barter app: people post items and trade them with each other, without money. Trades are turn-based between two people.
>
> The demo account is already set up with trades at each stage, with a second account ("Win-Win Demo Partner"):
> • Profile tab: the partner has made an offer on one of the demo account's posts. Tap the post's OFFERS bar to select a trade with BARTER.
> • Barter tab → BARTER: a trade in progress, and it's the demo account's turn. Use the action wheel to add, remove or counter, or accept.
> • Barter tab → CLOSE: an agreed trade with a meeting place and time, ready to review.
> To start a new trade, open any post in the Feed tab and choose OFFER or QUERY. We respond from the partner account within a few hours during review.
>
> User-generated content: every user agrees to our Terms (which forbid objectionable content and abusive users) before signing up, and must confirm they're 18 or older. Posts and messages are filtered for objectionable words. Any post or person can be reported (the ! button on a post, or on a profile), and reports are reviewed within 24 hours, removing content and accounts that break the Terms. Users can block anyone (from the report prompt or on their profile), which hides that person's content immediately.
>
> Account deletion: Settings → Account → Delete Account.

Update the bullets to match the trades actually set up, and make sure the
"reviewed within 24 hours" promise is one you'll keep: Apple checks for it
(guideline 1.2).

### Demo accounts

1. **Demo account** (the reviewer's sign-in): a believable name and profile
   photo, 2–3 posts and a saved safe exchange location.
2. **Demo partner**: 5–10 posts across a few kinds of item, with your own
   photos, and a saved exchange location, so the feed doesn't look empty.
3. Right before submitting, set up the trades the notes describe:
   - the partner offers on one of the demo account's posts;
   - a trade in BARTER where it's the demo account's turn;
   - a trade agreed with a place and a time.

   Bartering turns are declined automatically after 48 hours, so leave the
   demo account holding the turn, and redo it if Apple asks you to resubmit.
4. Keep an eye on the partner account during review, to answer anything
   the reviewer starts.

## Age rating

(App Information → Age Rating: a questionnaire, not free text)

Answer it honestly for what's in the app:

- **User-generated content:** yes: people post items and photos, and send
  questions in trades.
- **Messaging / chat:** yes: questions and answers between users.
- **Meeting people in person:** yes, if asked: trades end in a meetup.
- Violence, sexual content, profanity, gambling, alcohol/drugs, horror: none.
  (Posting alcohol, tobacco and drugs is against the Terms.)
- **Unrestricted web access:** no.

Since the Terms already require users to be 18+, pick the 18+ rating if the
questionnaire offers a choice. It matches what users agree to.

## App Privacy

(App Privacy → Get Started: a questionnaire. Matches docs/privacy.md.)

**Do you or your third-party partners collect data from this app?** Yes.
**Tracking** (used to follow people across other companies' apps or sites
for ads): **No**, for everything below.

| Data type | Collected | Linked to the user | Purpose |
| --- | --- | --- | --- |
| Contact Info → Name | Yes | Yes | App Functionality |
| Contact Info → Email Address | Yes | Yes | App Functionality |
| Contact Info → Phone Number | Yes (optional, on the profile) | Yes | App Functionality |
| User Content → Photos or Videos | Yes (posts and profile photo) | Yes | App Functionality |
| User Content → Other User Content | Yes (posts, questions and answers, trade moves, reviews, saved exchange locations, reports) | Yes | App Functionality |
| Identifiers → User ID | Yes (account ID) | Yes | App Functionality |
| Identifiers → Device ID | Yes (the push notification token) | Yes | App Functionality |
| Diagnostics → Crash Data | Yes (Sentry) | Yes (account ID) | App Functionality |
| Diagnostics → Other Diagnostic Data | Yes (Sentry error reports) | Yes | App Functionality |

Not collected: device location (it stays on the phone, to center maps),
contacts, browsing history, search history, purchases, financial info,
health, sensitive info, and advertising data.
