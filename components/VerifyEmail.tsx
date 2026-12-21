// Shown instead of the app while a signed-in account's email isn't verified.
// Firebase sends the email (sendEmailVerification); the link in it opens a
// Firebase page that marks the address verified. This screen then notices,
// when the app comes back to the foreground or on the button, and calls
// onVerified so the app can open.
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, AppState, StyleSheet, TouchableOpacity, View } from 'react-native';
import { Text } from '@/components/AppText';
import { sendEmailVerification, signOut } from 'firebase/auth';
import { auth } from '@/lib/firebase';
import { unregisterPush } from '@/lib/push';
import { colors, globalFonts } from '@/styles/globalStyles';

// Firebase limits how many verification emails one account can get, so the
// button waits between sends.
const RESEND_COOLDOWN_SECONDS = 60;

// Set by sign-up: this screen sends the first email itself when it opens,
// awaited and with errors shown, the same way RESEND does. (Sent from the
// sign-up screen, its errors were hidden and it raced this screen opening.)
let sendOnOpen = false;
export function sendVerificationEmailOnOpen(on: boolean) {
	sendOnOpen = on;
}

export default function VerifyEmail({ onVerified }: { onVerified: () => void }) {
	const [checking, setChecking] = useState(false);
	const [sending, setSending] = useState(false);
	const [cooldown, setCooldown] = useState(0);
	// Whether an email went out from this screen; until then it says to tap SEND.
	const [sent, setSent] = useState(false);
	const email = auth.currentUser?.email ?? 'your email address';

	// Always calls the latest onVerified without making `check` change on every render.
	const onVerifiedRef = useRef(onVerified);
	onVerifiedRef.current = onVerified;

	// The cooldown counts down once a second.
	useEffect(() => {
		if (cooldown <= 0) return;
		const timer = setTimeout(() => setCooldown(c => c - 1), 1000);
		return () => clearTimeout(timer);
	}, [cooldown]);

	// Ask Firebase again whether the address is verified. A person who tapped
	// the button gets told when it isn't yet; the automatic check stays quiet.
	const check = useCallback(async (askedByUser: boolean) => {
		const user = auth.currentUser;
		if (!user) return;
		setChecking(true);
		try {
			await user.reload();
			if (user.emailVerified) {
				// The sign-in token says "not verified" until it's refreshed, and
				// the server reads that claim, so get a new one before going on.
				await user.getIdToken(true);
				onVerifiedRef.current();
				return;
			}
			if (askedByUser) {
				alert("We haven't seen your verification yet. Tap the link in the email, then try again.");
			}
		} catch {
			if (askedByUser) alert("Couldn't check right now. Please try again.");
		} finally {
			setChecking(false);
		}
	}, []);

	// Tapping the link opens the browser; coming back to the app checks again.
	useEffect(() => {
		const subscription = AppState.addEventListener('change', state => {
			if (state === 'active') check(false);
		});
		return () => subscription.remove();
	}, [check]);

	// Also check once on opening: the link may have been tapped on another
	// device, or while the app was closed.
	useEffect(() => {
		check(false);
	}, [check]);

	// No popup when it goes out: the text above and the RESEND countdown say so.
	const send = useCallback(async () => {
		const user = auth.currentUser;
		if (!user) return;
		setSending(true);
		try {
			await sendEmailVerification(user);
			setSent(true);
			setCooldown(RESEND_COOLDOWN_SECONDS);
		} catch (e: any) {
			alert(
				e?.code === 'auth/too-many-requests'
					? 'Too many emails sent. Please wait a few minutes and try again.'
					: "Couldn't send the email. Please try again.",
			);
		} finally {
			setSending(false);
		}
	}, []);

	// Just signed up: send the first email now.
	useEffect(() => {
		if (!sendOnOpen) return;
		sendOnOpen = false;
		send();
	}, [send]);

	const resend = () => {
		if (sending || cooldown > 0) return;
		send();
	};

	const logOut = async () => {
		try {
			await unregisterPush();
			await signOut(auth);
		} catch (e: any) {
			alert("Couldn't log out: " + e.message);
		}
	};

	const canResend = !sending && cooldown === 0;

	return (
		<View style={styles.container}>
			<View style={styles.headerBanner}>
				<Text style={styles.headerText}>Check your email</Text>
			</View>
			{sent || sending ? (
				<>
					<Text style={styles.bodyText}>
						{sent ? 'We sent a verification link to' : 'Sending a verification link to'}
					</Text>
					<Text style={styles.emailText}>{email}</Text>
					<Text style={styles.bodyText}>Tap the link, then come back here. Can't find it? Check your spam folder.</Text>
				</>
			) : (
				<>
					<Text style={styles.bodyText}>Verify your email to keep going:</Text>
					<Text style={styles.emailText}>{email}</Text>
					<Text style={styles.bodyText}>Tap SEND EMAIL for a verification link, then come back here.</Text>
				</>
			)}

			{checking ? (
				<ActivityIndicator size={'small'} color="#fff" style={{ margin: 28 }} />
			) : (
				<View style={styles.buttons}>
					<TouchableOpacity
						disabled={!canResend}
						activeOpacity={0.7}
						style={styles.button}
						onPress={resend}
						testID="verify-resend"
						accessibilityRole="button"
						accessibilityLabel="Resend the verification email"
					>
						<Text style={[styles.buttonText, canResend && styles.buttonTextActive]}>
							{cooldown > 0 ? `RESEND IN ${cooldown}s` : sent ? 'RESEND EMAIL' : 'SEND EMAIL'}
						</Text>
					</TouchableOpacity>
					<TouchableOpacity
						activeOpacity={0.7}
						style={styles.button}
						onPress={() => check(true)}
						testID="verify-check"
						accessibilityRole="button"
						accessibilityLabel="I've verified my email"
					>
						<Text style={[styles.buttonText, styles.buttonTextActive]}>I'VE VERIFIED</Text>
					</TouchableOpacity>
					<TouchableOpacity
						activeOpacity={0.7}
						style={[styles.button, styles.lastButton]}
						onPress={logOut}
						testID="verify-log-out"
						accessibilityRole="button"
						accessibilityLabel="Log out"
					>
						<Text style={[styles.buttonText, styles.buttonTextActive]}>LOG OUT</Text>
					</TouchableOpacity>
				</View>
			)}
		</View>
	);
}

// The same look as the login screen.
const styles = StyleSheet.create({
	container: {
		flex: 1,
		justifyContent: 'center',
		backgroundColor: colors.ui.background,
	},
	headerBanner: {
		marginHorizontal: 12,
		marginVertical: 4,
		height: 44,
		borderTopLeftRadius: 25,
		borderTopRightRadius: 25,
		borderBottomLeftRadius: 2,
		borderBottomRightRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'center',
		alignItems: 'center',
	},
	headerText: {
		color: colors.text.white,
		fontFamily: globalFonts.bold,
		fontSize: 20,
	},
	bodyText: {
		color: colors.ui.secondarydisabled,
		fontFamily: globalFonts.regular,
		fontSize: 16,
		lineHeight: 22,
		marginHorizontal: 16,
		marginVertical: 8,
	},
	emailText: {
		color: colors.text.white,
		fontFamily: globalFonts.bold,
		fontSize: 16,
		marginHorizontal: 16,
	},
	// Spaced like the login form: 8 between items, 4 above and below.
	buttons: {
		marginHorizontal: 12,
		marginVertical: 4,
		gap: 8,
	},
	// Square like the login screen's fields; the last button rounds off the
	// bottom, as SIGN IN / SIGN UP do there.
	button: {
		height: 44,
		borderRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'center',
		alignItems: 'center',
	},
	lastButton: {
		borderBottomLeftRadius: 25,
		borderBottomRightRadius: 25,
	},
	// Grey until usable (RESEND during its countdown), white otherwise, as on login.
	buttonText: {
		color: colors.ui.secondarydisabled,
		fontFamily: globalFonts.bold,
		fontSize: 20,
	},
	buttonTextActive: {
		color: colors.text.white,
	},
});
