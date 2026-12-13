// lib/share.ts: a post's link, and the share sheet.
import { Platform, Share } from 'react-native';
import { postLink, sharePost, SHARE_HOST } from '@/lib/share';

test('links go to the post on the app’s own address', () => {
	expect(SHARE_HOST).toBe('winwin.samart.digital'); // also app.json's associatedDomains
	expect(postLink('abc123')).toBe('https://winwin.samart.digital/p/abc123');
});

test('the share sheet gets just the link, so Messages sends only its preview', async () => {
	const share = jest.spyOn(Share, 'share').mockResolvedValue({ action: 'sharedAction' } as any);
	await sharePost('abc123');
	expect(share).toHaveBeenLastCalledWith({ url: 'https://winwin.samart.digital/p/abc123' });
});

test('on Android the link goes in the message (its sheet has no url)', async () => {
	const share = jest.spyOn(Share, 'share').mockResolvedValue({ action: 'sharedAction' } as any);
	const os = Platform.OS;
	Object.defineProperty(Platform, 'OS', { value: 'android', configurable: true });
	await sharePost('abc123');
	Object.defineProperty(Platform, 'OS', { value: os, configurable: true });
	expect(share).toHaveBeenLastCalledWith({ message: 'https://winwin.samart.digital/p/abc123' });
});

test('app.json lets the app open those links itself', () => {
	const config = require('../app.json');
	expect(config.expo.ios.associatedDomains).toEqual([`applinks:${SHARE_HOST}`]);
});
