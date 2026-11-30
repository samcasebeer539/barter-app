// lib/monitoring.ts: crash and error reporting (Sentry). Off without a DSN;
// with one, private settings, and only bug-like failures are reported.
import * as Sentry from '@sentry/react-native';
import { ApiError } from '@/lib/apiError';

const sentry = Sentry as jest.Mocked<typeof Sentry>;

function load(dsn?: string) {
  let mod: typeof import('@/lib/monitoring') | undefined;
  const before = process.env.EXPO_PUBLIC_SENTRY_DSN;
  if (dsn) process.env.EXPO_PUBLIC_SENTRY_DSN = dsn;
  else delete process.env.EXPO_PUBLIC_SENTRY_DSN;
  jest.isolateModules(() => {
    mod = require('@/lib/monitoring');
  });
  if (before === undefined) delete process.env.EXPO_PUBLIC_SENTRY_DSN;
  else process.env.EXPO_PUBLIC_SENTRY_DSN = before;
  return mod!;
}

beforeEach(() => jest.clearAllMocks());

test('without a DSN nothing starts and nothing is sent', () => {
  const m = load();
  m.initMonitoring();
  m.setMonitoredAccount('alice');
  m.reportError(new Error('bug'));
  expect(m.monitoringOn).toBe(false);
  expect(sentry.init).not.toHaveBeenCalled();
  expect(sentry.setUser).not.toHaveBeenCalled();
  expect(sentry.captureException).not.toHaveBeenCalled();
});

test('with a DSN: starts with no automatic personal details', () => {
  const m = load('https://public@sentry.example/1');
  m.initMonitoring();
  expect(sentry.init).toHaveBeenCalledWith(
    expect.objectContaining({ dsn: 'https://public@sentry.example/1', sendDefaultPii: false }),
  );
});

test('request breadcrumbs lose their query string (search text)', () => {
  const m = load('https://public@sentry.example/1');
  const crumb = { category: 'fetch', data: { url: 'https://api.test/dev/feed/search?q=my+bike', method: 'GET' } };
  expect(m.withoutQueryStrings(crumb).data).toEqual({ url: 'https://api.test/dev/feed/search', method: 'GET' });
  expect(m.withoutQueryStrings({ category: 'ui' })).toEqual({ category: 'ui' });
});

test('only bug-like failures are reported, tagged with what failed', () => {
  const m = load('https://public@sentry.example/1');
  m.reportError(new ApiError('That item has already been traded', 409), 'Your offer');
  m.reportError(new ApiError('Something went wrong', 500), 'x'); // the server reports its own
  m.reportError(new ApiError('Network request failed', 0), 'x');
  m.reportError(new Error('Network request failed'), 'x');
  m.reportError(Object.assign(new Error('retry'), { code: 'storage/retry-limit-exceeded' }), 'x');
  expect(sentry.captureException).not.toHaveBeenCalled();

  const bug = new TypeError("Cannot read properties of undefined (reading 'name')");
  m.reportError(bug, "Couldn't save your post");
  expect(sentry.captureException).toHaveBeenCalledWith(bug, { tags: { action: "Couldn't save your post" } });
});

test('the signed-in account id is attached, and cleared on sign-out', () => {
  const m = load('https://public@sentry.example/1');
  m.setMonitoredAccount('alice');
  m.setMonitoredAccount(null);
  expect(sentry.setUser.mock.calls).toEqual([[{ id: 'alice' }], [null]]);
});

test('showError reports a bug, not an everyday refusal', () => {
  const alert = jest.spyOn(require('react-native').Alert, 'alert').mockImplementation(() => {});
  jest.spyOn(console, 'warn').mockImplementation(() => {});
  const report = jest.spyOn(require('@/lib/monitoring'), 'reportError');
  const { showError } = require('@/lib/errors');
  showError("Couldn't save", new Error('boom'));
  expect(report).toHaveBeenCalledWith(expect.any(Error), "Couldn't save");
  alert.mockRestore();
});

test('the test error (Settings, development builds) is sent only with a DSN', () => {
  expect(load().sendTestError()).toBe(false);
  expect(sentry.captureException).not.toHaveBeenCalled();
  expect(load('https://public@sentry.example/1').sendTestError()).toBe(true);
  expect(sentry.captureException).toHaveBeenCalledWith(
    expect.objectContaining({ message: expect.stringMatching(/^Test error/) }),
  );
});
