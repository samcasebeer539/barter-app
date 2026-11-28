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

// The root layout's answer: the signed-in account has no profile. Only the
// check decides this (not just being signed in), so signing in never
// flashes the finish step while the check is still running.
let missing = false;
const missingListeners = new Set<() => void>();

export function setProfileMissing(value: boolean) {
  if (value === missing) return;
  missing = value;
  missingListeners.forEach(listener => listener());
}

export function isProfileMissing() {
  return missing;
}

export function onProfileMissingChange(listener: () => void): () => void {
  missingListeners.add(listener);
  return () => {
    missingListeners.delete(listener);
  };
}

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
