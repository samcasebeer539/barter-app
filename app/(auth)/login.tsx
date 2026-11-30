import { useState, useSyncExternalStore } from 'react';
import {
  Text,
  View,
  StyleSheet,
  TextInput,
  KeyboardAvoidingView,
  ActivityIndicator,
  TouchableOpacity,
  Platform,
} from 'react-native';
import { auth } from '@/lib/firebase';
import { createUserWithEmailAndPassword, signInWithEmailAndPassword, signOut } from 'firebase/auth';
import { colors, globalFonts } from '../../styles/globalStyles';
import { apiJson } from '@/lib/api';
import { TEXT_LIMITS } from '@/config/textLimits';
import { unregisterPush } from '@/lib/push';
import legal from '@/config/legal.json';
import { useRouter } from 'expo-router';
import { FontAwesome6 } from '@expo/vector-icons';
import { beginSignUp, endSignUp, isProfileMissing, onProfileMissingChange, profileCreated } from '@/lib/profileStatus';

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

  const signUp = async () => {
    // If there is currently a sign in happening, stop the extra sign in
    if (loading) return;
    // Checked before loading starts (it used to leave the form stuck on
    // the spinner after this alert).
    if (!firstName.trim() || !lastName.trim()) {
      alert('Please enter your first and last name.');
      return;
    }
    if (!agreed) {
      alert("Please confirm you're 18 or older and agree to the Terms and Privacy Policy.");
      return;
    }
    setLoading(true);
    beginSignUp();
    try {
      await createUserWithEmailAndPassword(auth, email, password);
      // Creates the account's record on the server, with first and last
      // name. If this fails you're signed in with no profile: the alert
      // says so, and FINISH (below) tries again with the same name.
      await apiJson('/dev/create_user', {
        method: 'POST',
        body: { firstName, lastName, acceptedTermsVersion: legal.version },
      });
    } catch (e: any) {
      // If the account was made but its profile wasn't, the root layout's
      // check (after endSignUp) finds no profile and the finish step shows.
      alert('Sign Up Failed: ' + e.message);
    } finally {
      setLoading(false);
      endSignUp();
    }
  };

  const finishProfile = async () => {
    if (loading) return;
    if (!firstName.trim() || !lastName.trim()) {
      alert('Please enter your first and last name.');
      return;
    }
    if (!agreed) {
      alert("Please confirm you're 18 or older and agree to the Terms and Privacy Policy.");
      return;
    }
    setLoading(true);
    try {
      await apiJson('/dev/create_user', {
        method: 'POST',
        body: { firstName, lastName, acceptedTermsVersion: legal.version },
      });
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
      await signOut(auth);
    } catch (e: any) {
      alert("Couldn't log out: " + e.message);
    }
  };

  const signIn = async () => {
    // If there is currently a sign in happening, stop the extra sign in
    if (loading) {
      return;
    }
    setLoading(true);
    try {
      await signInWithEmailAndPassword(auth, email, password);
    } catch (e: any) {
      alert('Sign In Failed: ' + e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSignInPress = () => {
    if (!isSigningUp) {
      // already selected — submit
      signIn();
    } else {
      // switch to sign in mode
      setIsSigningUp(false);
    }
  };

  const handleSignUpPress = () => {
    if (isSigningUp) {
      // already selected — submit
      signUp();
    } else {
      // switch to sign up mode
      setIsSigningUp(true);
    }
  };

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
            {!isSigningUp && (
              <View style={styles.headerBanner}>
                <Text style={styles.headerText}>Welcome Back!</Text>
              </View>
            )}
            {isSigningUp && (
              <View style={styles.headerBanner}>
                <Text style={styles.headerText}>Welcome to Win-Win!</Text>
              </View>
            )}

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
            ) : (
              <View style={styles.signButtonRow}>
                {/* Like the app's tab bars: the selected one's letters light up.
                Tapping the selected one submits; the other switches to it. */}
                <TouchableOpacity
                  disabled={loading}
                  activeOpacity={0.7}
                  style={styles.signInButton}
                  onPress={handleSignInPress}
                  testID="sign-in"
                  accessibilityRole="button"
                  accessibilityLabel="Sign in"
                  accessibilityState={{ selected: !isSigningUp }}
                >
                  <Text style={[styles.buttonText, !isSigningUp && styles.buttonTextActive]}>SIGN IN</Text>
                </TouchableOpacity>
                <TouchableOpacity
                  disabled={loading}
                  activeOpacity={0.7}
                  style={styles.signUpButton}
                  onPress={handleSignUpPress}
                  testID="sign-up"
                  accessibilityRole="button"
                  accessibilityLabel="Sign up"
                  accessibilityState={{ selected: isSigningUp }}
                >
                  <Text style={[styles.buttonText, isSigningUp && styles.buttonTextActive]}>SIGN UP</Text>
                </TouchableOpacity>
              </View>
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
    borderBottomRightRadius: 2,
    backgroundColor: colors.ui.secondary,
    justifyContent: 'center',
    alignItems: 'center',
  },
  signUpButton: {
    flex: 1,
    height: 44,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 2,
    borderBottomLeftRadius: 2,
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
});
