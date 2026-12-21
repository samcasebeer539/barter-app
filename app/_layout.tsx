import { DarkTheme, Stack, ThemeProvider, useRouter, useSegments } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { onAuthStateChanged, User } from 'firebase/auth';
import { auth } from '@/lib/firebase';
import { colors } from '@/styles/globalStyles';
import { View, ActivityIndicator } from 'react-native';
import { clearSessionCaches } from '@/lib/session';
import { initMonitoring, setMonitoredAccount, withMonitoring } from '@/lib/monitoring';
import { StatusBar } from 'expo-status-bar';
import { apiJson } from '@/lib/api';
import { ApiError } from '@/lib/apiError';
import { isSigningUp, onProfileChange, setProfileMissing } from '@/lib/profileStatus';
import * as Notifications from 'expo-notifications';
import { registerForPush, notificationRoute } from '@/lib/push';
import VerifyEmail from '@/components/VerifyEmail';
import { useFonts } from 'expo-font';
import * as SystemUI from 'expo-system-ui';

const BLACK_THEME = {
	...DarkTheme,
	colors: { ...DarkTheme.colors, background: colors.ui.background, card: colors.ui.background },
};

// The window behind the app: black, so screen transitions never show white.
SystemUI.setBackgroundColorAsync(colors.ui.background).catch(() => {});

// Before anything renders, so a crash on the first screen is reported too.
initMonitoring();

function RootLayout() {
	// Loaded here, before any screen draws: loaded only in the tabs, the
	// screens outside them (login, Check your email, settings) drew in the
	// system font on a fresh launch until a reload.
	const [fontsLoaded, fontError] = useFonts({
		'Roboto-Regular': require('@/assets/fonts/Roboto-Regular.ttf'),
		'RobotoCondensed-SemiBold': require('@/assets/fonts/RobotoCondensed-SemiBold.ttf'),
		Michel: require('@/assets/fonts/michel.otf'),
	});
	const [initializing, setInitializing] = useState(true);
	const [user, setUser] = useState<User | null>(null);
	// Whether the signed-in account has a profile on the server: null while
	// checking (or signed out). See lib/profileStatus.
	const [hasProfile, setHasProfile] = useState<boolean | null>(null);
	// Tell the login screen (its finish step) what the check found.
	useEffect(() => setProfileMissing(hasProfile === false), [hasProfile]);
	const [profileCheck, setProfileCheck] = useState(0);
	const [emailVerified, setEmailVerified] = useState(false);

	const router = useRouter();
	const segments = useSegments();

	useEffect(() => {
		let currentUid: string | null | undefined;
		const unsubscribe = onAuthStateChanged(auth, user => {
			// A different account (or none): drop the last one's cached data.
			const uid = user?.uid ?? null;
			if (currentUid !== undefined && uid !== currentUid) clearSessionCaches();
			currentUid = uid;
			setMonitoredAccount(uid);
			setUser(user);
			setInitializing(false);
			setEmailVerified(!!user?.emailVerified);
		});

		return unsubscribe;
	}, []);

	// Check again when a sign-up finishes or a profile is made.
	useEffect(() => onProfileChange(() => setProfileCheck(n => n + 1)), []);

	useEffect(() => {
		if (!user) {
			setHasProfile(null);
			return;
		}
		if (isSigningUp()) return; // login.tsx is making the profile; it says when it's done
		let live = true;
		apiJson('/dev/user_data')
			.then(() => live && setHasProfile(true))
			.catch(err => {
				if (!live) return;
				// Only "no profile" sends you to finish setting up. Anything else
				// (offline, the server down) lets the screens show their own errors.
				setHasProfile(!(err instanceof ApiError && err.status === 404));
			});
		return () => {
			live = false;
		};
	}, [user, profileCheck]);

	// Signed in with a profile: register this phone for "your turn"
	// notifications (asks for permission the first time).
	useEffect(() => {
		if (user && hasProfile) registerForPush();
	}, [user, hasProfile]);

	// Tapping a notification opens the barter screen, once you're signed in
	// (also when the tap launched the app). Each tap is handled once.
	const lastTap = Notifications.useLastNotificationResponse();
	const handledTap = useRef<string | null>(null);
	useEffect(() => {
		if (!lastTap || !user || !hasProfile) return;
		const id = lastTap.notification.request.identifier;
		if (handledTap.current === id) return;
		handledTap.current = id;
		const route = notificationRoute(lastTap.notification.request.content.data);
		if (route) router.push(route as any);
	}, [lastTap, user, hasProfile, router]);

	useEffect(() => {
		if (initializing) return;
		if (user && !emailVerified) {
			return;
		}

		const inAuthGroup = segments[0] === '(auth)';
		const atRoot = (segments as string[]).length === 0;

		// If user is not logged in or currently not in an authorization tab, send to auth tab
		if (!user && !inAuthGroup) {
			router.replace('/login');
		}
		// Signed in without a profile: finish setting up (login.tsx's finish mode).
		else if (user && hasProfile === false) {
			if (!inAuthGroup) router.replace('/login');
		}
		// if user is logged in and (on login page OR at the root (/)), send to feed
		else if (user && hasProfile && (inAuthGroup || atRoot)) {
			router.replace('/feed');
		}
	}, [user, hasProfile, initializing, segments, router, emailVerified]);

	// A font that fails to load still lets the app open, in the system font.
	if (!fontsLoaded && !fontError) {
		return (
			<View style={{ flex: 1, backgroundColor: colors.ui.background }}>
				<StatusBar style="light" />
			</View>
		);
	}

	if (user && !emailVerified) {
		return <VerifyEmail onVerified={() => setEmailVerified(true)} />;
	}

	if (initializing)
		return (
			<View
				style={{
					alignItems: 'center',
					justifyContent: 'center',
					flex: 1,
					backgroundColor: colors.ui.background,
				}}
			>
				<StatusBar style="light" />
				<ActivityIndicator size="large" color="#fff" />
			</View>
		);

	// The app is dark everywhere, so the status bar (time, battery) is white
	// on every screen. Expo Go sets its own, which hid this in development.
	// The dark navigation theme, black: the navigators and tab screens behind
	// each page are otherwise near-white, and showed at the edges while sliding
	// to and from settings.
	return (
		<ThemeProvider value={BLACK_THEME}>
			<StatusBar style="light" />
			<Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.ui.background } }} />
		</ThemeProvider>
	);
}

export default withMonitoring(RootLayout);
