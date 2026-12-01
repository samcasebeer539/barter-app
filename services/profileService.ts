// services/profileService.ts
//
// Everything the profile screen shows, in one request (GET /dev/profile_page),
// instead of separate requests for your user, posts, saved locations,
// incoming offers, incoming questions and the offerers' profiles.
import { apiJsonIfChanged } from '@/lib/api';
import { User, Post, Locations, FeedProfile } from '@/types/index';
import { toUser } from './userService';
import { toPost } from './postService';
import { toFeedProfile } from './offererService';
import type { IncomingOffer, IncomingQuery } from './tradeService';
import { AppSettings, toAppSettings } from '@/lib/settingsCache';

export interface ProfilePage {
	user: User;
	posts: Post[];
	locations: Locations[];
	incomingOffers: IncomingOffer[];
	incomingQueries: IncomingQuery[];
	/** Everyone with a pending offer on your posts, keyed by user id. */
	offererProfiles: Record<string, FeedProfile>;
	settings: AppSettings;
	/** Pass back as knownVersion to get null if nothing has changed. */
	version: string;
}

/** The whole profile, or null if knownVersion is given and nothing has
 *  changed since (the server answers 204 with no body). */
export async function getProfilePage(knownVersion = ''): Promise<ProfilePage | null> {
	const result = await apiJsonIfChanged('/dev/profile_page', knownVersion);
	if (!result.changed) return null;
	const data = result.data;
	return {
		user: toUser(data.user),
		// Traded posts show only in your trade history, not on your profile
		// (the server leaves them out; this covers older servers).
		posts: (data.posts ?? []).map(toPost).filter((p: Post) => !p.traded),
		locations: data.locations ?? [],
		incomingOffers: data.incomingOffers ?? [],
		incomingQueries: data.incomingQueries ?? [],
		offererProfiles: Object.fromEntries(
			Object.entries(data.offererProfiles ?? {}).map(([id, p]) => [id, toFeedProfile(p)]),
		),
		settings: toAppSettings(data.settings),
		version: result.version,
	};
}
