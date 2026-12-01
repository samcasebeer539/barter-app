// lib/push.ts: registering this phone for "your turn" notifications.
import * as Notifications from 'expo-notifications';

jest.mock('@/lib/api', () => ({ apiJson: jest.fn(async () => ({})) }));
const mockSettings = { notificationsEnabled: true };
jest.mock('@/lib/settingsCache', () => ({ getSettings: async () => ({ locationAllowed: true, ...mockSettings }) }));

import { apiJson } from '@/lib/api';
import { registerForPush, unregisterPush, notificationsBlockedByPhone } from '@/lib/push';

const N = Notifications as jest.Mocked<typeof Notifications>;
const perms = (status: string, canAskAgain = true) => ({ status, canAskAgain }) as any;

beforeEach(async () => {
  mockSettings.notificationsEnabled = true;
  N.getPermissionsAsync.mockResolvedValue(perms('granted'));
  N.requestPermissionsAsync.mockResolvedValue(perms('granted'));
  N.getExpoPushTokenAsync.mockResolvedValue({ data: 'ExponentPushToken[abc]', type: 'expo' });
  await unregisterPush(); // forget the last test's token
  (apiJson as jest.Mock).mockClear();
});

test('allowed: sends this phone token to the server', async () => {
  await expect(registerForPush()).resolves.toBe(true);
  expect(apiJson).toHaveBeenCalledWith('/dev/push_token', {
    method: 'POST',
    body: { token: 'ExponentPushToken[abc]' },
  });
});

test('first time: asks the phone for permission', async () => {
  N.getPermissionsAsync.mockResolvedValue(perms('undetermined'));
  await expect(registerForPush()).resolves.toBe(true);
  expect(N.requestPermissionsAsync).toHaveBeenCalled();
});

test("once refused, it doesn't nag on every sign-in, only when the toggle is turned on", async () => {
  N.getPermissionsAsync.mockResolvedValue(perms('denied', true));
  N.requestPermissionsAsync.mockResolvedValue(perms('denied', true));
  await expect(registerForPush()).resolves.toBe(false);
  expect(N.requestPermissionsAsync).not.toHaveBeenCalled();
  await registerForPush({ ask: true });
  expect(N.requestPermissionsAsync).toHaveBeenCalled();
  expect(apiJson).not.toHaveBeenCalled();
});

test('the Notifications setting off: nothing is asked or sent', async () => {
  mockSettings.notificationsEnabled = false;
  await expect(registerForPush({ ask: true })).resolves.toBe(false);
  expect(N.getPermissionsAsync).not.toHaveBeenCalled();
  expect(apiJson).not.toHaveBeenCalled();
});

test('no push token (a simulator) or offline: just false, never throws', async () => {
  jest.spyOn(console, 'warn').mockImplementation(() => {});
  N.getExpoPushTokenAsync.mockRejectedValueOnce(new Error('no APNs on a simulator'));
  await expect(registerForPush()).resolves.toBe(false);
});

test('signing out forgets this phone on the server, once', async () => {
  await registerForPush();
  (apiJson as jest.Mock).mockClear();
  await unregisterPush();
  expect(apiJson).toHaveBeenCalledWith('/dev/push_token', {
    method: 'DELETE',
    body: { token: 'ExponentPushToken[abc]' },
  });
  await unregisterPush();
  expect(apiJson).toHaveBeenCalledTimes(1);
});

test('knows when only the phone settings can turn them back on', async () => {
  N.getPermissionsAsync.mockResolvedValue(perms('denied', false));
  await expect(notificationsBlockedByPhone()).resolves.toBe(true);
  N.getPermissionsAsync.mockResolvedValue(perms('undetermined', true));
  await expect(notificationsBlockedByPhone()).resolves.toBe(false);
});

test('a tap opens the right place: your profile, or the trade tab', () => {
  const { notificationRoute } = require('@/lib/push');
  expect(notificationRoute({ screen: 'profile', gameId: 'g' })).toBe('/profile');
  expect(notificationRoute({ screen: 'barter', tab: 'close' })).toMatch(/^\/barter\?tab=close&at=\d+$/);
  expect(notificationRoute({ screen: 'barter', tab: 'barter' })).toMatch(/^\/barter\?tab=barter&/);
  expect(notificationRoute({ screen: 'barter' })).toMatch(/^\/barter\?tab=open&/);
  expect(notificationRoute({ screen: 'elsewhere' })).toBeNull();
  expect(notificationRoute(undefined)).toBeNull();
});
