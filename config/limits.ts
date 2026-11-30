// config/limits.ts
//
// Caps the app enforces. The server enforces the same numbers
// (backend/helpers.py), so change them in both places.

/** Posts per account. ADD POST turns off at this many. */
export const MAX_POSTS = 99;

/** Agreeing to a meetup needs it at least this many hours away. The server
 * refuses the final ACCEPT otherwise (trade_details/accept MEETUP_MIN_LEAD). */
export const MEETUP_MIN_LEAD_HOURS = 2;

/** Why a proposed meetup time can't be agreed to now, or null if it can.
 * `at` is the server's proposed_at; without one (older trades) it's allowed. */
export function meetupTimeProblem(at: string | undefined | null, now: number = Date.now()): 'passed' | 'soon' | null {
  if (!at) return null;
  // The server sends these as UTC without a zone; read them as UTC.
  const ms = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(at) ? at : `${at}Z`);
  if (Number.isNaN(ms)) return null;
  if (ms <= now) return 'passed';
  if (ms < now + MEETUP_MIN_LEAD_HOURS * 60 * 60 * 1000) return 'soon';
  return null;
}
