import { useState, useSyncExternalStore } from 'react';
import { View, StyleSheet, KeyboardAvoidingView, ActivityIndicator, TouchableOpacity, Platform } from 'react-native';
import { Text, TextInput } from '@/components/AppText';
import { auth } from '@/lib/firebase';
import {
	createUserWithEmailAndPassword,
	signInWithEmailAndPassword,
	sendPasswordResetEmail,
	signOut,
} from 'firebase/auth';
// import {
// 	GoogleSignin,
// 	isSuccessResponse,
// 	isErrorWithCode,
// 	statusCodes,
// } from '@react-native-google-signin/google-signin';
import { colors, globalFonts } from '../../styles/globalStyles';
import { apiJson } from '@/lib/api';
import { TEXT_LIMITS } from '@/config/textLimits';
import { unregisterPush } from '@/lib/push';
import { sendVerificationEmailOnOpen } from '@/components/VerifyEmail';
import legal from '@/config/legal.json';
import { useRouter } from 'expo-router';
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { beginSignUp, endSignUp, isProfileMissing, onProfileMissingChange, profileCreated } from '@/lib/profileStatus';

// GoogleSignin.configure({
// 	webClientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID,
// });

export default function HandleLogin() {
	const [email, setEmail] = useState('');
	const [password, setPassword] = useState('');
	const [firstName, setFirstName] = useState('');
	const [lastName, setLastName] = useState('');
	const [loading, setLoading] = useState(false);
	const [isSigningUp, setIsSigningUp] = useState(false);
	// "I'm 18 or older and agree to the Terms and Privacy Policy": required
	// to sign up (or finish setting up). The server records the version.
	const [agreed, setAgreed] = useState(false);
	const router = useRouter();
	// Signed in, but no profile yet: the root layout's check found none (it
	// sends you here). Just your name, then FINISH makes the profile. See
	// lib/profileStatus.
	const finishing = useSyncExternalStore(onProfileMissingChange, isProfileMissing);

	// The server address comes from EXPO_PUBLIC_API_URL in .env (your IP
	// address); lib/api adds it and the sign-in token to every request.

	const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
	const AGREE_MESSAGE = "Please confirm you're 18 or older and agree to the Terms and Privacy Policy.";

	// First and last name checks, shared by SIGN UP and FINISH.
	const nameProblem = (first: string, last: string): string | null => {
		if (!first.trim() || !last.trim()) return 'Please enter your first and last name.';
		return null;
	};

	// The server half of sign-up. SIGN UP and FINISH both end here.
	const createProfile = () =>
		apiJson('/dev/create_user', {
			method: 'POST',
			body: { firstName, lastName, acceptedTermsVersion: legal.version },
		});

	const signUp = async () => {
		if (loading) return;

		// Checked in the same order as the fields on screen, and before loading
		// starts, so the form never sticks on the spinner.
		const nameIssue = nameProblem(firstName, lastName);
		if (nameIssue) {
			alert(nameIssue);
			return;
		}
		const trimmedEmail = email.trim();
		if (!trimmedEmail) {
			alert('Please enter an email.');
			return;
		}
		if (!EMAIL_PATTERN.test(trimmedEmail)) {
			alert('Please enter a valid email.');
			return;
		}
		if (!password) {
			alert('Please enter a password.');
			return;
		}
		if (!agreed) {
			alert(AGREE_MESSAGE);
			return;
		}

		setLoading(true);
		beginSignUp();
		try {
			// The "Check your email" screen sends the verification email when it
			// opens. It can open before createUser returns, so ask first.
			sendVerificationEmailOnOpen(true);
			await createUserWithEmailAndPassword(auth, trimmedEmail, password);
			// If this fails you're signed in with no profile: the alert says so, and
			// FINISH (the "Almost there!" step) tries again with the same name.
			await createProfile();
		} catch (e: any) {
			sendVerificationEmailOnOpen(false); // no account was made (or the email went already)
			alert(getSignUpErrorMessage(e));
		} finally {
			setLoading(false);
			endSignUp();
		}
	};

	const finishProfile = async () => {
		if (loading) return;
		const nameIssue = nameProblem(firstName, lastName);
		if (nameIssue) {
			alert(nameIssue);
			return;
		}
		if (!agreed) {
			alert(AGREE_MESSAGE);
			return;
		}
		setLoading(true);
		try {
			await createProfile();
			profileCreated(); // the root layout checks again and opens the app
		} catch (e: any) {
			alert("Couldn't finish setting up: " + e.message);
		} finally {
			setLoading(false);
		}
	};

	const logOut = async () => {
		try {
			await unregisterPush();
			// await GoogleSignin.signOut().catch(() => {}); // ignore if not signed in with Google
			await signOut(auth);
		} catch (e: any) {
			alert("Couldn't log out: " + e.message);
		}
	};

	const getSignUpErrorMessage = (e: any): string => {
		switch (e?.code) {
			case 'auth/email-already-in-use':
				return 'An account with this email already exists. Try signing in instead.';
			case 'auth/invalid-email':
				return 'Please enter a valid email.';
			case 'auth/weak-password':
			case 'auth/password-does-not-meet-requirements':
				return 'Please choose a stronger password (at least 6 characters).';
			case 'auth/network-request-failed':
				return "Couldn't connect. Check your internet connection and try again.";
			default:
				// Firebase errors carry an 'auth/...' code. Anything else came from our
				// server after the account was made; the "Almost there!" step takes over.
				return e?.code?.startsWith?.('auth/')
					? 'Sign Up Failed: Please try again'
					: 'Your account was created, but setting up your profile failed. Please tap FINISH to try again.';
		}
	};

	const getSignInErrorMessage = (e: any) => {
		switch (e?.code) {
			case 'auth/invalid-credential':
			case 'auth/wrong-password':
			case 'auth/user-not-found':
				return 'The login information is incorrect.';
			case 'auth/invalid-email':
				return 'Please enter a valid email.';
			default:
				return 'Sign In Failed: Please try again'; // anything unexpected
		}
	};

	const getResetErrorMessage = (e: any) => {
		switch (e?.code) {
			case 'auth/user-not-found':
				// Same answer whether or not the account exists, so this screen
				// can't be used to find out who has one.
				return "If an account exists for that email, we've sent a link to reset your password. Check your spam folder if you don't see it.";
			case 'auth/invalid-email':
				return 'Please enter a valid email.';
			case 'auth/too-many-requests':
				return 'Too many attempts. Please wait a few minutes and try again.';
			case 'auth/network-request-failed':
				return "Couldn't connect. Check your internet connection and try again.";
			default:
				return "Couldn't send the reset email. Please try again.";
		}
	};

	const forgotPassword = async () => {
		if (loading) return;

		// Checked before loading starts, so the form never sticks on the spinner.
		const trimmedEmail = email.trim();
		if (!trimmedEmail) {
			alert('Please enter your email above, then tap Forgot password.');
			return;
		}
		if (!EMAIL_PATTERN.test(trimmedEmail)) {
			alert('Please enter a valid email.');
			return;
		}

		setLoading(true);
		try {
			await sendPasswordResetEmail(auth, trimmedEmail);
			alert(
				"If an account exists for that email, we've sent a link to reset your password. Check your spam folder if you don't see it.",
			);
		} catch (e: any) {
			alert(getResetErrorMessage(e));
		} finally {
			setLoading(false);
		}
	};

	const signIn = async () => {
		// If there is currently a sign in happening, stop the extra sign in
		if (loading) {
			return;
		}

		const trimmedEmail = email.trim();
		if (!trimmedEmail) {
			alert('Please enter an email.');
			return;
		}

		if (!password) {
			alert('Please enter a password.');
			return;
		}

		const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
		if (!EMAIL_PATTERN.test(trimmedEmail)) {
			alert('Please enter a valid email.');
			return;
		}

		setLoading(true);
		try {
			await signInWithEmailAndPassword(auth, trimmedEmail, password);
		} catch (e: any) {
			alert(getSignInErrorMessage(e));
		} finally {
			setLoading(false);
		}
	};

	// const signInWithGoogle = async () => {
	//     if (loading) return;
	//     setLoading(true);
	//     try {
	//         await GoogleSignin.hasPlayServices();
	//         const response = await GoogleSignin.signIn();
	//         if (!isSuccessResponse(response)) return; // user closed the Google sheet

	//         const idToken = response.data.idToken;
	//         if (!idToken) throw new Error('Google did not return an ID token.');
	//         await signInWithCredential(auth, GoogleAuthProvider.credential(idToken));
	//         // A first-time Google user has no profile yet, so the root layout's check
	//         // sends them to your existing "Almost there!" step (name + terms).
	//     } catch (e: any) {
	//         if (isErrorWithCode(e) && e.code === statusCodes.IN_PROGRESS) return;
	//         alert('Google Sign In Failed: ' + e.message);
	//     } finally {
	//         setLoading(false);
	//     }
	// };

	// const handleSignInPress = () => {
	// 	if (!isSigningUp) {
	// 		// already selected — submit
	// 		signIn();
	// 	} else {
	// 		// switch to sign in mode
	// 		setIsSigningUp(false);
	// 	}
	// };

	// const handleSignUpPress = () => {
	// 	if (isSigningUp) {
	// 		// already selected — submit
	// 		signUp();
	// 	} else {
	// 		// switch to sign up mode
	// 		setIsSigningUp(true);
	// 	}
	// };

	const agreement = (
		<View style={styles.agreeRow}>
			<TouchableOpacity
				testID="agree"
				onPress={() => setAgreed(v => !v)}
				hitSlop={8}
				accessibilityRole="checkbox"
				accessibilityState={{ checked: agreed }}
				accessibilityLabel="I'm 18 or older and agree to the Terms and Privacy Policy"
			>
				<FontAwesome6
					name={agreed ? 'square-check' : 'square'}
					size={22}
					color={agreed ? '#fff' : colors.ui.secondarydisabled}
				/>
			</TouchableOpacity>
			<Text style={styles.agreeText}>
				I'm 18 or older and agree to the{' '}
				<Text style={styles.agreeLink} accessibilityRole="link" onPress={() => router.push('/legal?doc=terms')}>
					Terms
				</Text>{' '}
				and{' '}
				<Text style={styles.agreeLink} accessibilityRole="link" onPress={() => router.push('/legal?doc=privacy')}>
					Privacy Policy
				</Text>
			</Text>
		</View>
	);

	return (
		// The keyboard-avoiding view is the whole screen: when the keyboard
		// opens, the screen it centers the form in shrinks to the space above
		// it. (Sized to just the form, as before, it only bumped a little.)
		// Android resizes the screen for the keyboard itself.
		<KeyboardAvoidingView style={styles.container} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
			<View style={styles.form}>
				{finishing ? (
					<>
						<View style={styles.headerBanner}>
							<Text style={styles.headerText}>Almost there!</Text>
						</View>
						<Text style={styles.finishText}>Add your name to finish setting up your account.</Text>
						<TextInput
							keyboardAppearance="dark"
							returnKeyType="done"
							style={styles.input}
							value={firstName}
							onChangeText={setFirstName}
							testID="first-name"
							placeholder="First Name"
							maxLength={TEXT_LIMITS.firstName}
							placeholderTextColor={colors.ui.secondarydisabled}
						/>
						<TextInput
							keyboardAppearance="dark"
							returnKeyType="done"
							style={styles.input}
							value={lastName}
							onChangeText={setLastName}
							testID="last-name"
							placeholder="Last Name"
							maxLength={TEXT_LIMITS.lastName}
							placeholderTextColor={colors.ui.secondarydisabled}
						/>
						{agreement}
						{loading ? (
							<ActivityIndicator size={'small'} color="#fff" style={{ margin: 28 }} />
						) : (
							<View style={styles.signButtonRow}>
								<TouchableOpacity
									activeOpacity={0.7}
									style={styles.signInButton}
									onPress={finishProfile}
									testID="finish-profile"
									accessibilityRole="button"
									accessibilityLabel="Finish"
								>
									<Text style={[styles.buttonText, styles.buttonTextActive]}>FINISH</Text>
								</TouchableOpacity>
								<TouchableOpacity
									activeOpacity={0.7}
									style={styles.signUpButton}
									onPress={logOut}
									accessibilityRole="button"
									accessibilityLabel="Log out"
								>
									<Text style={styles.buttonText}>LOG OUT</Text>
								</TouchableOpacity>
							</View>
						)}
					</>
				) : (
					<>
						<View style={styles.headerBanner}>
							<Text style={styles.headerText}>{isSigningUp ? 'Welcome to Win-Win!' : 'Welcome back!'}</Text>
						</View>

						{isSigningUp && (
							<TextInput
								keyboardAppearance="dark"
								returnKeyType="done"
								style={styles.input}
								value={firstName}
								onChangeText={setFirstName}
								testID="first-name"
								placeholder="First Name"
								maxLength={TEXT_LIMITS.firstName}
								placeholderTextColor={colors.ui.secondarydisabled}
							/>
						)}
						{isSigningUp && (
							<TextInput
								keyboardAppearance="dark"
								returnKeyType="done"
								style={styles.input}
								value={lastName}
								onChangeText={setLastName}
								testID="last-name"
								placeholder="Last Name"
								maxLength={TEXT_LIMITS.lastName}
								placeholderTextColor={colors.ui.secondarydisabled}
							/>
						)}
						<TextInput
							keyboardAppearance="dark"
							returnKeyType="done"
							style={styles.input}
							value={email}
							onChangeText={setEmail}
							autoCapitalize="none"
							keyboardType="email-address"
							testID="email"
							placeholder="Email"
							maxLength={TEXT_LIMITS.email}
							placeholderTextColor={colors.ui.secondarydisabled}
						/>
						<TextInput
							keyboardAppearance="dark"
							returnKeyType="done"
							style={styles.input}
							value={password}
							onChangeText={setPassword}
							secureTextEntry
							testID="password"
							placeholder="Password"
							maxLength={TEXT_LIMITS.password}
							placeholderTextColor={colors.ui.secondarydisabled}
						/>
						{isSigningUp && agreement}

						{loading ? (
							<ActivityIndicator size={'small'} color="#fff" style={{ margin: 28 }} />
						) : isSigningUp ? (
							<View style={styles.signButtonRow}>
								<TouchableOpacity
									disabled={loading}
									activeOpacity={0.7}
									style={[styles.signUpButton, { flex: 1 }]}
									onPress={signUp}
									testID="sign-up"
									accessibilityRole="button"
									accessibilityLabel="Sign up"
									// accessibilityState={{ selected: !isSigningUp }}
								>
									<Text style={[styles.buttonText, styles.buttonTextActive]}>SIGN UP</Text>
								</TouchableOpacity>
							</View>
						) : (
							<>
								<View style={styles.signButtonRow}>
									<TouchableOpacity
										disabled={loading}
										activeOpacity={0.7}
										style={[styles.signInButton, { flex: 1 }]}
										onPress={signIn}
										testID="sign-in"
										accessibilityRole="button"
										accessibilityLabel="Sign in"
										// accessibilityState={{ selected: isSigningUp }}
									>
										<Text style={[styles.buttonText, styles.buttonTextActive]}>SIGN IN</Text>
									</TouchableOpacity>
								</View>

								{/* <View style={styles.orRow}>
                                <View style={styles.orLine} />
                                <Text style={styles.orText}>OR</Text>
                                <View style={styles.orLine} />
                            </View> */}

								{/* <TouchableOpacity
                                activeOpacity={0.7}
                                style={[styles.input, styles.googleButton]}
                                onPress={signInWithGoogle}
                                testID="google-sign-in"
                                accessibilityRole="button"
                                accessibilityLabel="Sign in with Google"
                            >
                                <FontAwesome6 name="google" brand size={18} color="#fff" />
                                <Text style={[styles.buttonText, styles.buttonTextActive]}>SIGN IN WITH GOOGLE</Text>
                            </TouchableOpacity> */}
							</>
						)}

						<View style={styles.switchRow}>
							<Text style={styles.switchText}>
								{isSigningUp ? 'Already have an account? ' : "Don't have an account with us? "}
							</Text>
							<TouchableOpacity
								disabled={loading}
								hitSlop={8}
								onPress={() => setIsSigningUp(v => !v)}
								testID={isSigningUp ? 'switch-to-sign-in' : 'switch-to-sign-up'}
								accessibilityRole="button"
							>
								<Text style={styles.switchLink}>{isSigningUp ? 'Sign in' : 'Sign up here'}</Text>
							</TouchableOpacity>
						</View>
						{!isSigningUp && (
							<TouchableOpacity
								disabled={loading}
								hitSlop={8}
								onPress={forgotPassword}
								style={styles.forgotRow}
								testID="forgot-password"
								accessibilityRole="button"
								accessibilityLabel="Forgot password"
							>
								<Text style={styles.switchLink}>Forgot password?</Text>
							</TouchableOpacity>
						)}
					</>
				)}
			</View>
		</KeyboardAvoidingView>
	);
}

const styles = StyleSheet.create({
	container: {
		marginHorizontal: 0,
		flex: 1,
		justifyContent: 'center',
		backgroundColor: colors.ui.background,
	},
	form: {
		width: '100%',
	},
	// Like the feed's search field: dark box, white text.
	input: {
		marginVertical: 4,
		marginHorizontal: 12,
		height: 44,
		paddingHorizontal: 16,
		borderRadius: 2,
		backgroundColor: colors.ui.secondary,
		color: '#fff',
		fontSize: 16,
		fontWeight: '600',
		fontFamily: globalFonts.regular,
	},
	signButtonRow: {
		flexDirection: 'row',
		justifyContent: 'space-between',
		gap: 4,
		marginHorizontal: 12,
		marginVertical: 4,
	},
	signInButton: {
		flex: 1,
		height: 44,
		borderTopLeftRadius: 2,
		borderTopRightRadius: 2,
		borderBottomLeftRadius: 25,
		borderBottomRightRadius: 25,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'center',
		alignItems: 'center',
	},
	signUpButton: {
		flex: 1,
		height: 44,
		borderTopLeftRadius: 2,
		borderTopRightRadius: 2,
		borderBottomLeftRadius: 25,
		borderBottomRightRadius: 25,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'center',
		alignItems: 'center',
	},
	// The tab bars' text (OPEN / BARTER / CLOSE): grey, white when selected.
	buttonText: {
		color: colors.ui.secondarydisabled,
		fontFamily: globalFonts.bold,
		fontSize: 20,
	},
	buttonTextActive: {
		color: '#fff',
	},
	agreeRow: {
		flexDirection: 'row',
		alignItems: 'center',
		gap: 12,
		marginHorizontal: 16,
		marginVertical: 8,
	},
	agreeText: {
		flex: 1,
		color: colors.ui.secondarydisabled,
		fontFamily: globalFonts.regular,
		fontSize: 16,
		lineHeight: 22,
	},
	agreeLink: {
		color: '#fff',
		fontFamily: globalFonts.bold,
	},
	finishText: {
		color: colors.ui.secondarydisabled,
		fontFamily: globalFonts.regular,
		fontSize: 16,
		marginHorizontal: 16,
		marginVertical: 8,
	},
	headerText: {
		color: '#fff',
		fontFamily: globalFonts.bold,
		fontSize: 20,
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
	orRow: { flexDirection: 'row', alignItems: 'center', marginVertical: 16 },
	orLine: { flex: 1, height: StyleSheet.hairlineWidth, backgroundColor: colors.ui.secondarydisabled },
	orText: { color: colors.ui.secondarydisabled, marginHorizontal: 12 },
	// googleButton: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 },
	switchRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', marginTop: 24 },
	switchText: { color: colors.ui.secondarydisabled },
	switchLink: { color: '#fff', textDecorationLine: 'underline' },
	forgotRow: { alignSelf: 'center', marginTop: 12 },
});
