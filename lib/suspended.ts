// lib/suspended.ts
//
// A banned account (see backend/moderation.py): the server answers 403
// { suspended: true } to everything. Say so once and sign out; Firebase
// won't let them back in.
import { Alert } from 'react-native';
import { getAuth, signOut } from 'firebase/auth';

let telling = false;

export function handleSuspended(message?: string) {
	if (telling) return;
	telling = true;
	Alert.alert(
		'Account suspended',
		message || 'This account has been suspended. Contact winwin.app.support@gmail.com.',
		[{ text: 'OK', onPress: () => (telling = false) }],
	);
	signOut(getAuth()).catch(() => {});
}

/** For tests. */
export function resetSuspended() {
	telling = false;
}
