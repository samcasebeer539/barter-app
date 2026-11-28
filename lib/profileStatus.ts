// Whether the signed-in Firebase account has a profile on the server.
//
// Signing up is two steps: the Firebase account, then the profile
// (/dev/create_user, with your name). If the second never happens (it
// failed, or the app points at a new database), you're signed in with no
// profile, and every screen would fail. The root layout checks once per
// sign-in and, with no profile, sends you to finish setting up (login.tsx).
//
// During a normal sign-up the check waits (beginSignUp / endSignUp), so the
// "finish" screen doesn't flash between the two steps.

let signingUp = false;
const listeners = new Set<() => void>();

const notify = () => listeners.forEach(listener => listener());

export function beginSignUp() {
  signingUp = true;
}

/** Sign-up finished (or failed): check the profile again. */
export function endSignUp() {
  signingUp = false;
  notify();
}

export function isSigningUp() {
  return signingUp;
}

/** A profile was just made (finishing sign-up): check again. */
export function profileCreated() {
  notify();
}

export function onProfileChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
