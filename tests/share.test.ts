// lib/share.ts: a post's link, and the share sheet.
import { Share } from 'react-native';
import { postLink, sharePost, SHARE_HOST } from '@/lib/share';

test('links go to the post on the app’s own address', () => {
	expect(SHARE_HOST).toBe('winwin.samart.digital'); // also app.json's associatedDomains
	expect(postLink('abc123')).toBe('https://winwin.samart.digital/p/abc123');
});

test('the share sheet gets the link (for the preview) and a line about it', async () => {
	const share = jest.spyOn(Share, 'share').mockResolvedValue({ action: 'sharedAction' } as any);
	await sharePost('abc123', 'Lamp');
	expect(share).toHaveBeenCalledWith({ message: '“Lamp” on Win-Win', url: 'https://winwin.samart.digital/p/abc123' });
});

test('app.json lets the app open those links itself', () => {
	const config = require('../app.json');
	expect(config.expo.ios.associatedDomains).toEqual([`applinks:${SHARE_HOST}`]);
});
