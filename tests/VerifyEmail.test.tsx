// components/VerifyEmail.tsx: the "check your email" screen.
import React from 'react';
import { render, screen, fireEvent, act } from '@testing-library/react-native';

// The signed-in user. Firebase's reload() refreshes emailVerified, so tests
// flip it inside reload().
const mockUser: any = {
	email: 'ana@example.com',
	emailVerified: false,
	reload: jest.fn(async () => {}),
	getIdToken: jest.fn(async () => 'token'),
};
jest.mock('@/lib/firebase', () => ({
	auth: {
		get currentUser() {
			return mockUser;
		},
	},
}));
jest.mock('firebase/auth', () => ({
	sendEmailVerification: jest.fn(async () => {}),
	signOut: jest.fn(async () => {}),
}));
jest.mock('@/lib/push', () => ({ unregisterPush: jest.fn(async () => {}) }));

import VerifyEmail from '@/components/VerifyEmail';
import { sendEmailVerification, signOut } from 'firebase/auth';

const alertMock = jest.fn();
beforeEach(() => {
	(globalThis as any).alert = alertMock;
	alertMock.mockClear();
	mockUser.emailVerified = false;
	mockUser.reload.mockClear();
	mockUser.getIdToken.mockClear();
	(sendEmailVerification as jest.Mock).mockClear();
	(signOut as jest.Mock).mockClear();
});

const tap = (label: string) => fireEvent.press(screen.getByText(label));
const flush = () =>
	act(async () => {
		for (let i = 0; i < 4; i++) await Promise.resolve();
	});

test('says which address the link was sent to', async () => {
	await render(<VerifyEmail onVerified={jest.fn()} />);
	expect(screen.getByText('Check your email')).toBeTruthy();
	expect(screen.getByText('ana@example.com')).toBeTruthy();
});

test('RESEND EMAIL sends another email, then waits before allowing one more', async () => {
	await render(<VerifyEmail onVerified={jest.fn()} />);
	await tap('RESEND EMAIL');
	await flush();
	expect(sendEmailVerification).toHaveBeenCalledWith(mockUser);
	expect(screen.getByText('RESEND IN 60s')).toBeTruthy();
	await tap('RESEND IN 60s'); // waiting: nothing happens
	await flush();
	expect(sendEmailVerification).toHaveBeenCalledTimes(1);
});

test('when Firebase says too many emails were sent, it says to wait', async () => {
	(sendEmailVerification as jest.Mock).mockRejectedValueOnce({ code: 'auth/too-many-requests' });
	await render(<VerifyEmail onVerified={jest.fn()} />);
	await tap('RESEND EMAIL');
	await flush();
	expect(alertMock).toHaveBeenCalledWith('Too many emails sent. Please wait a few minutes and try again.');
	expect(screen.getByText('RESEND EMAIL')).toBeTruthy(); // no wait started: it never went out
});

test('checks once on its own when it opens (verified on another device, or while the app was closed)', async () => {
	const onVerified = jest.fn();
	mockUser.emailVerified = true;
	await render(<VerifyEmail onVerified={onVerified} />);
	await flush();
	expect(onVerified).toHaveBeenCalled();
	expect(mockUser.getIdToken).toHaveBeenCalledWith(true);
});

test("I'VE VERIFIED opens the app once the address is verified, with a fresh token", async () => {
	const onVerified = jest.fn();
	await render(<VerifyEmail onVerified={onVerified} />);
	await flush(); // the check that runs when the screen opens
	mockUser.reload.mockClear();
	mockUser.reload.mockImplementationOnce(async () => {
		mockUser.emailVerified = true; // what the link did
	});
	await tap("I'VE VERIFIED");
	await flush();
	expect(mockUser.reload).toHaveBeenCalled();
	expect(mockUser.getIdToken).toHaveBeenCalledWith(true); // so the server sees email_verified: true
	expect(onVerified).toHaveBeenCalled();
});

test("I'VE VERIFIED before verifying says so and stays on the screen", async () => {
	const onVerified = jest.fn();
	await render(<VerifyEmail onVerified={onVerified} />);
	await tap("I'VE VERIFIED");
	await flush();
	expect(alertMock).toHaveBeenCalledWith(
		"We haven't seen your verification yet. Tap the link in the email, then try again.",
	);
	expect(onVerified).not.toHaveBeenCalled();
	expect(screen.getByText("I'VE VERIFIED")).toBeTruthy(); // buttons are back, not stuck checking
});

test('if the check itself fails, says so and can be tried again', async () => {
	await render(<VerifyEmail onVerified={jest.fn()} />);
	await flush(); // the check that runs when the screen opens
	mockUser.reload.mockRejectedValueOnce(new Error('offline'));
	await tap("I'VE VERIFIED");
	await flush();
	expect(alertMock).toHaveBeenCalledWith("Couldn't check right now. Please try again.");
	expect(screen.getByText("I'VE VERIFIED")).toBeTruthy();
});

test('LOG OUT signs you out', async () => {
	await render(<VerifyEmail onVerified={jest.fn()} />);
	await tap('LOG OUT');
	await flush();
	expect(signOut).toHaveBeenCalled();
});
