// app/(auth)/login.tsx: signing in and signing up.
import React from 'react';
import { render, screen, fireEvent, act } from '@testing-library/react-native';

// currentUser: who's signed in (null: nobody). Tests set it.
jest.mock('@/lib/firebase', () => ({ auth: { name: 'test-auth', currentUser: null } }));
jest.mock('firebase/auth', () => ({
	createUserWithEmailAndPassword: jest.fn(async () => ({})),
	signInWithEmailAndPassword: jest.fn(async () => ({})),
	signOut: jest.fn(async () => {}),
	onAuthStateChanged: jest.fn(() => () => {}),
}));
jest.mock('@/lib/api', () => ({ apiJson: jest.fn(async () => ({})) }));
const mockPush = jest.fn();
jest.mock('expo-router', () => ({ useRouter: () => ({ push: mockPush }) }));

import Login from '@/app/(auth)/login';
import { createUserWithEmailAndPassword, signInWithEmailAndPassword } from 'firebase/auth';
import { apiJson } from '@/lib/api';
import { TEXT_LIMITS } from '@/config/textLimits';

const alertMock = jest.fn();
beforeEach(() => {
	(globalThis as any).alert = alertMock;
	alertMock.mockClear();
	require('@/lib/firebase').auth.currentUser = null;
	require('@/lib/profileStatus').setProfileMissing(false);
});
// What the root layout's check found: no profile (see lib/profileStatus).
const layoutFindsNoProfile = () => act(async () => require('@/lib/profileStatus').setProfileMissing(true));

const type = (placeholder: string, text: string) =>
	fireEvent.changeText(screen.getByPlaceholderText(placeholder), text);
const tap = (label: string) => fireEvent.press(screen.getByText(label));
// The links under the form. They only switch modes; they never submit.
const goToSignUp = () => tap('Sign up here'); // sign-in mode: "Don't have an account with us? Sign up here"
const goToSignIn = () => tap('Sign in'); // sign-up mode: "Already have an account? Sign in"
// The "I'm 18 or older and agree to the Terms and Privacy Policy" box.
const agree = () => fireEvent.press(screen.getByTestId('agree'));
const flush = () =>
	act(async () => {
		for (let i = 0; i < 4; i++) await Promise.resolve();
	});

// ── what's on screen ─────────────────────────────────────────────────────────

test('opens in sign-in mode: email, password, SIGN IN, and a link to sign up', async () => {
	await render(<Login />);
	expect(screen.getByText('Welcome back!')).toBeTruthy();
	expect(screen.getByPlaceholderText('Email')).toBeTruthy();
	expect(screen.getByPlaceholderText('Password')).toBeTruthy();
	expect(screen.getByText('SIGN IN')).toBeTruthy();
	expect(screen.getByText("Don't have an account with us?")).toBeTruthy();
	expect(screen.getByText('Sign up here')).toBeTruthy();
	// The sign-up extras stay hidden until you switch.
	expect(screen.queryByPlaceholderText('First Name')).toBeNull();
	expect(screen.queryByPlaceholderText('Last Name')).toBeNull();
	expect(screen.queryByTestId('agree')).toBeNull();
	expect(screen.queryByText('SIGN UP')).toBeNull();
});

test('no Google sign-in for now: just email sign in and sign up', async () => {
	await render(<Login />);
	expect(screen.queryByTestId('google-sign-in')).toBeNull();
	expect(screen.queryByText('SIGN IN WITH GOOGLE')).toBeNull();
	expect(screen.queryByText('OR')).toBeNull();
});

test('each mode shows just its own button, with lit-up letters', async () => {
	const { StyleSheet } = require('react-native');
	await render(<Login />);
	const color = (label: string) => StyleSheet.flatten(screen.getByText(label).props.style).color;
	expect(color('SIGN IN')).toBe('#fff');
	expect(screen.queryByText('SIGN UP')).toBeNull();
	await goToSignUp();
	expect(color('SIGN UP')).toBe('#fff');
	expect(screen.queryByText('SIGN IN')).toBeNull();
});

// ── signing in ───────────────────────────────────────────────────────────────

test('sign in: SIGN IN submits the email and password', async () => {
	await render(<Login />);
	await type('Email', 'alice@example.com');
	await type('Password', 'hunter22');
	await tap('SIGN IN');
	await flush();
	expect(signInWithEmailAndPassword).toHaveBeenCalledWith(
		expect.objectContaining({ name: 'test-auth' }),
		'alice@example.com',
		'hunter22',
	);
});

test('a failed sign in says why, and you can try again', async () => {
	(signInWithEmailAndPassword as jest.Mock).mockRejectedValueOnce(
		new Error('Firebase: Error (auth/invalid-credential).'),
	);
	await render(<Login />);
	await tap('SIGN IN');
	await flush();
	expect(alertMock).toHaveBeenCalledWith('Sign In Failed: Firebase: Error (auth/invalid-credential).');
	expect(screen.getByText('SIGN IN')).toBeTruthy(); // button back, not stuck loading
});

// ── signing up ───────────────────────────────────────────────────────────────

test('sign up: "Sign up here" switches modes (with name fields) without submitting; SIGN UP submits', async () => {
	await render(<Login />);
	await goToSignUp();
	expect(screen.getByText('Welcome to Win-Win!')).toBeTruthy();
	expect(screen.getByText('Already have an account?')).toBeTruthy();
	expect(createUserWithEmailAndPassword).not.toHaveBeenCalled(); // that tap only switched modes
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await type('Email', 'ana@example.com');
	await type('Password', 'hunter22');
	await agree();
	await tap('SIGN UP');
	await flush();
	expect(createUserWithEmailAndPassword).toHaveBeenCalledWith(
		expect.objectContaining({ name: 'test-auth' }),
		'ana@example.com',
		'hunter22',
	);
	expect(apiJson).toHaveBeenCalledWith('/dev/create_user', {
		method: 'POST',
		body: { firstName: 'Ana', lastName: 'Ruiz', acceptedTermsVersion: require('@/config/legal.json').version },
	});
});

test("sign up needs both names; the form isn't left stuck loading", async () => {
	await render(<Login />);
	await goToSignUp();
	await type('First Name', 'Ana');
	await agree();
	await tap('SIGN UP');
	await flush();
	expect(alertMock).toHaveBeenCalledWith('Please enter your first and last name.');
	expect(createUserWithEmailAndPassword).not.toHaveBeenCalled();
	await type('Last Name', 'Ruiz');
	await tap('SIGN UP'); // still tappable
	await flush();
	expect(createUserWithEmailAndPassword).toHaveBeenCalled();
});

test("if the account record can't be created on the server, says so", async () => {
	(apiJson as jest.Mock).mockRejectedValueOnce(new Error('Missing name fields'));
	await render(<Login />);
	await goToSignUp();
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await agree();
	await tap('SIGN UP');
	await flush();
	expect(alertMock).toHaveBeenCalledWith('Sign Up Failed: Missing name fields');
});

test('switching back to sign in hides the name fields and submits nothing', async () => {
	await render(<Login />);
	await goToSignUp();
	await goToSignIn();
	expect(screen.getByText('Welcome back!')).toBeTruthy();
	expect(screen.queryByPlaceholderText('First Name')).toBeNull();
	expect(screen.queryByTestId('agree')).toBeNull();
	expect(signInWithEmailAndPassword).not.toHaveBeenCalled(); // that tap only switched modes
	expect(createUserWithEmailAndPassword).not.toHaveBeenCalled();
});

test('fields stop at the length limits', async () => {
	await render(<Login />);
	await goToSignUp();
	const limit = (p: string) => screen.getByPlaceholderText(p).props.maxLength;
	expect([limit('First Name'), limit('Last Name'), limit('Email'), limit('Password')]).toEqual([
		TEXT_LIMITS.firstName,
		TEXT_LIMITS.lastName,
		TEXT_LIMITS.email,
		TEXT_LIMITS.password,
	]);
});

// ── signed in, but no profile yet ────────────────────────────────────────────

test('signed in without a profile: asks for a name, FINISH makes the profile', async () => {
	const status = require('@/lib/profileStatus');
	const onChange = jest.fn();
	const stop = status.onProfileChange(onChange);
	require('@/lib/firebase').auth.currentUser = { uid: 'u1' };
	await render(<Login />);
	await layoutFindsNoProfile();
	expect(screen.getByText('Almost there!')).toBeTruthy();
	expect(screen.queryByPlaceholderText('Email')).toBeNull();
	expect(screen.queryByText('Sign up here')).toBeNull(); // no mode switching on this step
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await agree();
	await tap('FINISH');
	await flush();
	expect(apiJson).toHaveBeenLastCalledWith('/dev/create_user', {
		method: 'POST',
		body: { firstName: 'Ana', lastName: 'Ruiz', acceptedTermsVersion: require('@/config/legal.json').version },
	});
	expect(onChange).toHaveBeenCalled(); // the root layout checks again
	stop();
});

test('finishing needs both names; LOG OUT signs you out instead', async () => {
	const { signOut } = require('firebase/auth');
	require('@/lib/firebase').auth.currentUser = { uid: 'u1' };
	await render(<Login />);
	await layoutFindsNoProfile();
	await tap('FINISH');
	expect(alertMock).toHaveBeenCalledWith('Please enter your first and last name.');
	await tap('LOG OUT');
	expect(signOut).toHaveBeenCalled();
});

test('a sign-up whose profile step fails lands on finish, names kept', async () => {
	(apiJson as jest.Mock).mockRejectedValueOnce(new Error('Server down'));
	(createUserWithEmailAndPassword as jest.Mock).mockImplementationOnce(async () => {
		require('@/lib/firebase').auth.currentUser = { uid: 'new' };
		return {};
	});
	await render(<Login />);
	await goToSignUp();
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await type('Email', 'ana@example.com');
	await type('Password', 'secret1');
	await agree();
	await tap('SIGN UP');
	await flush();
	expect(alertMock).toHaveBeenCalledWith('Sign Up Failed: Server down');
	expect(require('@/lib/profileStatus').isSigningUp()).toBe(false); // so the layout checks
	await layoutFindsNoProfile();
	expect(screen.getByText('Almost there!')).toBeTruthy();
	expect(screen.getByPlaceholderText('First Name').props.value).toBe('Ana');
	expect(require('@/lib/profileStatus').isSigningUp()).toBe(false);
});

test('signing in never flashes the finish step while the profile check runs', async () => {
	(signInWithEmailAndPassword as jest.Mock).mockImplementationOnce(async () => {
		require('@/lib/firebase').auth.currentUser = { uid: 'alice' }; // Firebase: signed in
		return {};
	});
	await render(<Login />);
	await type('Email', 'alice@example.com');
	await type('Password', 'hunter22');
	await tap('SIGN IN');
	await flush();
	expect(screen.queryByText('Almost there!')).toBeNull();
	expect(screen.getByText('Welcome back!')).toBeTruthy();
});

// ── agreeing to the Terms ────────────────────────────────────────────────────

const AGREE_MSG = "Please confirm you're 18 or older and agree to the Terms and Privacy Policy.";

test("sign up won't go ahead until you confirm you're 18+ and agree", async () => {
	await render(<Login />);
	await goToSignUp();
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await type('Email', 'ana@example.com');
	await type('Password', 'hunter22');
	await tap('SIGN UP');
	await flush();
	expect(alertMock).toHaveBeenCalledWith(AGREE_MSG);
	expect(createUserWithEmailAndPassword).not.toHaveBeenCalled(); // no Firebase account either
	expect(screen.getByTestId('agree').props.accessibilityState).toEqual({ checked: false });
	await agree();
	expect(screen.getByTestId('agree').props.accessibilityState).toEqual({ checked: true });
});

test('finishing setting up needs the agreement too', async () => {
	require('@/lib/firebase').auth.currentUser = { uid: 'u1' };
	await render(<Login />);
	await layoutFindsNoProfile();
	await type('First Name', 'Ana');
	await type('Last Name', 'Ruiz');
	await tap('FINISH');
	expect(alertMock).toHaveBeenCalledWith(AGREE_MSG);
	expect(apiJson).not.toHaveBeenCalledWith('/dev/create_user', expect.anything());
});

test('the Terms and Privacy Policy links open them; signing in needs no agreement', async () => {
	await render(<Login />);
	expect(screen.queryByTestId('agree')).toBeNull(); // sign-in mode
	await goToSignUp();
	await fireEvent.press(screen.getByText('Terms'));
	await fireEvent.press(screen.getByText('Privacy Policy'));
	expect(mockPush.mock.calls).toEqual([['/legal?doc=terms'], ['/legal?doc=privacy']]);
});
