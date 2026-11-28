// config/limits.ts: when a proposed meetup time can still be agreed to.
import { meetupTimeProblem, MEETUP_MIN_LEAD_HOURS } from '@/config/limits';

const NOW = Date.parse('2026-12-01T12:00:00Z');
const H = 3600_000;

test('passed, too soon, or fine (at least MEETUP_MIN_LEAD_HOURS away)', () => {
  expect(MEETUP_MIN_LEAD_HOURS).toBe(2);
  expect(meetupTimeProblem(new Date(NOW - H).toISOString(), NOW)).toBe('passed');
  expect(meetupTimeProblem(new Date(NOW).toISOString(), NOW)).toBe('passed');
  expect(meetupTimeProblem(new Date(NOW + 1.5 * H).toISOString(), NOW)).toBe('soon');
  expect(meetupTimeProblem(new Date(NOW + 2 * H).toISOString(), NOW)).toBeNull();
  expect(meetupTimeProblem(new Date(NOW + 48 * H).toISOString(), NOW)).toBeNull();
});

test("the server's zone-less times are read as UTC, not phone time", () => {
  // 13:00 UTC is an hour away; read as Los Angeles time it would be 9 hours away.
  expect(meetupTimeProblem('2026-12-01T13:00:00', NOW)).toBe('soon');
  expect(meetupTimeProblem('2026-12-01T13:00:00+00:00', NOW)).toBe('soon');
});

test('trades from before times were saved as moments can always be accepted', () => {
  expect(meetupTimeProblem(undefined, NOW)).toBeNull();
  expect(meetupTimeProblem(null, NOW)).toBeNull();
  expect(meetupTimeProblem('garbage', NOW)).toBeNull();
});
