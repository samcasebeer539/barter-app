// lib/push.ts
//
// Push notifications ("Your turn"). The server sends them through Expo's
// push service (backend/push.py) to each phone's Expo push token, which the
// app registers here once you're signed in with a profile. Off when the
// Notifications setting is off (the server checks that too) or the phone
// hasn't allowed notifications.
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';
import { Platform } from 'react-native';
import { apiJson } from './api';
import { getSettings } from './settingsCache';

// While the app is open, still show the banner (you may be on another screen).
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

/** This phone's token, once registered for the signed-in account. */
let registeredToken: string | null = null;

function projectId(): string | undefined {
  return (Constants.expoConfig?.extra as any)?.eas?.projectId ?? (Constants as any).easConfig?.projectId;
}

/**
 * Register this phone for notifications, if the Notifications setting is on.
 * Asks the phone for permission the first time (or whenever `ask` is set,
 * e.g. the settings toggle was just turned on). Resolves whether
 * notifications will arrive. Never throws.
 */
export async function registerForPush({ ask = false }: { ask?: boolean } = {}): Promise<boolean> {
  try {
    if (!(await getSettings()).notificationsEnabled) return false;

    let { status, canAskAgain } = await Notifications.getPermissionsAsync();
    if (status !== 'granted' && canAskAgain && (ask || status === 'undetermined')) {
      ({ status } = await Notifications.requestPermissionsAsync());
    }
    if (status !== 'granted') return false;

    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('default', {
        name: 'Trades',
        // (Exported through a re-export the lint rule can't follow.)
        // eslint-disable-next-line import/namespace
        importance: Notifications.AndroidImportance.DEFAULT,
      });
    }

    const { data: token } = await Notifications.getExpoPushTokenAsync({ projectId: projectId() });
    await apiJson('/dev/push_token', { method: 'POST', body: { token } });
    registeredToken = token;
    return true;
  } catch (err) {
    // Simulators have no push token; offline is retried next sign-in.
    console.warn('Could not register for notifications:', err);
    return false;
  }
}

/** Whether the phone has notifications for this app turned off (so the
 *  settings toggle can say where to turn them on). */
export async function notificationsBlockedByPhone(): Promise<boolean> {
  try {
    const { status, canAskAgain } = await Notifications.getPermissionsAsync();
    return status !== 'granted' && !canAskAgain;
  } catch {
    return false;
  }
}

/** Signing out: stop sending this account's notifications to this phone.
 *  Call before signing out (it needs the sign-in). Never throws. */
export async function unregisterPush(): Promise<void> {
  const token = registeredToken;
  registeredToken = null;
  if (!token) return;
  try {
    await apiJson('/dev/push_token', { method: 'DELETE', body: { token } });
  } catch (err) {
    console.warn('Could not unregister notifications:', err);
  }
}

/** Where tapping a notification goes (the server says, in its data):
 *  offers and questions on your posts open your profile; everything else
 *  the barter screen, on the trade's tab. Null for anything unknown. */
export function notificationRoute(data: unknown): string | null {
  const d = (data ?? {}) as { screen?: unknown; tab?: unknown };
  if (d.screen === 'profile') return '/profile';
  if (d.screen === 'barter') {
    const tab = d.tab === 'barter' || d.tab === 'close' ? d.tab : 'open';
    return `/barter?tab=${tab}&at=${Date.now()}`;
  }
  return null;
}
