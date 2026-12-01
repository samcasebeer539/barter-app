# Win-Win

## Tech Stack

- Frontend: React Native + Expo
- Backend: MongoDB + Flask
- Testing: Expo Go on iPhone

## Prerequisites

Make sure you have these installed:
- Node.js
- npm or yarn
- Expo Go app on your iPhone ([Download from App Store](https://apps.apple.com/app/expo-go/id982107779))

## Setup Instructions

### 1. Clone the repository
```bash
git clone https://github.com/samcasebeer539/barter-app.git
cd barter-app
```

### 2. Install dependencies
```bash
npm install
```

### 3. Start the development frontend server
```bash
npm start
# or
npx expo start
# or
npx expo start --tunnel
# this is the one that works for me
npx expo start --tunnel --clear
# this worked when just tunnel didn't
```

### 4. Start the development backend server

```bash
python3 backend/init.py
```

### 5. Run on your iPhone
1. Open the Expo Go app on your iPhone
2. Scan the QR code shown in your terminal

## initial project structure

```
barter-app/
├── app/                    # App screens (Expo Router file-based routing)
│   ├── _layout.tsx        # Root layout with navigation
│   ├── feed.tsx          # Home screen
│   ├── barter.tsx       # Browse listings screen
│   └── profile.tsx        # User profile screen
├── components/
    ├── card.tsx   
├── assets/                # Images, fonts, etc. 
├── app.json              # Expo configuration
├── package.json          # Dependencies
├── tsconfig.json         # TypeScript config
└── README.md            # This file
```

## Features (To Be Implemented)
See GitHub Projects page

## Development Tips

### Hot Reload
Expo supports hot reload! Changes you make will automatically appear on your phone.

### Debugging
- Shake your phone to open the Expo dev menu
- Use React Native Debugger for advanced debugging

## Building for Production

Deploy:

```bash
# Build for iOS (requires Expo account)
eas build --platform ios

# Build for Android
eas build --platform android
```


## Code style

The app's code is indented with tabs and formatted by Prettier (settings in
`.prettierrc`; `.editorconfig` tells editors the same). The server's Python
keeps 4 spaces and is checked by Ruff.

- **Before each commit** a hook formats the files you're committing
  (`.husky/pre-commit`, set up by `npm install`), so they always pass the
  formatting check on GitHub.
- `npm run format` formats everything; `npm run format:check`, `npm run lint`
  and `npx tsc --noEmit` run the same checks as GitHub (the App tests
  workflow).
- To commit without the hook (rarely needed): `git commit --no-verify`.
