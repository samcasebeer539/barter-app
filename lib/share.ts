// lib/share.ts
//
// Sharing a post: a link to its page (backend/routes/share/route.py) on the
// app's own web address. With Win-Win installed the link opens the post in
// the app (universal links: app.json's associatedDomains and the server's
// /.well-known/apple-app-site-association); otherwise the page shows it,
// with link previews in Messages and other apps.
import { Platform, Share } from 'react-native';

/** Shared links' address: a custom domain pointed at the server, so links
 *  outlive a move between hosts. Also in app.json (ios.associatedDomains). */
export const SHARE_HOST = 'winwin.samart.digital';

export function postLink(postId: string): string {
	return `https://${SHARE_HOST}/p/${postId}`;
}

/** The share sheet with just the post's link: Messages shows its preview,
 *  titled "<title> (Win-Win)" by the page, with no extra text. Android's
 *  sheet only takes a message, so the link goes there. */
export async function sharePost(postId: string) {
	const url = postLink(postId);
	await Share.share(Platform.OS === 'ios' ? { url } : { message: url });
}
