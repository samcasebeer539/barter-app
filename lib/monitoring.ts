// lib/monitoring.ts
//
// Crash and error reporting with Sentry: crashes and unexpected errors on
// people's phones reach your Sentry project, so you hear about them.
//
// Off unless EXPO_PUBLIC_SENTRY_DSN is set (tests and local runs without
// it send nothing). Kept private: the error and where it happened, the
// device and app version, and the signed-in account's id (a random
// Firebase id). No request bodies (what people wrote), IP addresses or
// search text.
import * as Sentry from '@sentry/react-native';
import { ApiError } from './apiError';

const DSN = process.env.EXPO_PUBLIC_SENTRY_DSN;

export const monitoringOn = !!DSN;

/** A request breadcrumb without its URL's query string (?q=...). */
export function withoutQueryStrings(breadcrumb: Sentry.Breadcrumb): Sentry.Breadcrumb {
  const url = breadcrumb.data?.url;
  if (typeof url === 'string' && url.includes('?')) {
    return { ...breadcrumb, data: { ...breadcrumb.data, url: url.split('?')[0] } };
  }
  return breadcrumb;
}

export function initMonitoring() {
  if (!DSN) return;
  Sentry.init({
    dsn: DSN,
    environment: __DEV__ ? 'development' : 'production',
    // A sample of screens and requests is traced, so an error shows what led
    // to it (counts toward Sentry's quota: 10% in release builds).
    tracesSampleRate: __DEV__ ? 1.0 : 0.1,
    // No automatic personal details (IP address and the like). The SDK sends
    // no request bodies, screenshots or screen layouts unless asked.
    sendDefaultPii: false,
    // Breadcrumbs note the requests leading up to an error; a search's URL
    // has what the person typed, so query strings are dropped.
    beforeBreadcrumb: withoutQueryStrings,
  });
}

/** Tag reports with the signed-in account's id (or clear it on sign-out). */
export function setMonitoredAccount(uid: string | null | undefined) {
  if (!DSN) return;
  Sentry.setUser(uid ? { id: uid } : null);
}

/** Whether a failure is worth reporting: a bug, not an everyday refusal.
 *  Not: the server saying no (4xx, shown to the person as is), the server
 *  failing (it reports its own errors), or being offline. */
export function isReportable(err: unknown): boolean {
  // (By name too: a second copy of the module, as in tests, has its own class.)
  if (err instanceof ApiError || (err as { name?: unknown } | null)?.name === 'ApiError') return false;
  const code = (err as { code?: unknown } | null)?.code;
  if (code === 'storage/retry-limit-exceeded' || code === 'storage/canceled') return false;
  const message = err instanceof Error ? err.message : String(err ?? '');
  return !/network request failed|network error|timed out/i.test(message);
}

/** Report an unexpected failure (what the person was doing, and the error). */
export function reportError(err: unknown, what?: string) {
  if (!DSN || !isReportable(err)) return;
  Sentry.captureException(err, what ? { tags: { action: what } } : undefined);
}

/** Development builds only: send a test error, to check reports arrive. */
export function sendTestError() {
  if (!DSN) return false;
  Sentry.captureException(new Error('Test error from the Win-Win app (Settings, development build)'));
  return true;
}

/** The root component, wrapped so crashes anywhere in the app are reported. */
export const withMonitoring = <P extends object>(Component: React.ComponentType<P>): React.ComponentType<P> =>
  DSN ? (Sentry.wrap(Component as any) as React.ComponentType<P>) : Component;
