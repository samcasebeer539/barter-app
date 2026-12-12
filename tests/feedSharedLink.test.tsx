// A shared post link opens the post's deck on the feed (app/p/[id].tsx sends
// ?post= to app/(tabs)/feed.tsx).
import React from 'react';
import { Alert } from 'react-native';
import { render, act } from '@testing-library/react-native';

const mockRouter = { navigate: jest.fn(), setParams: jest.fn(), push: jest.fn(), replace: jest.fn() };
let mockParams: Record<string, string> = {};
jest.mock('expo-router', () => ({
	useRouter: () => mockRouter,
	useLocalSearchParams: () => mockParams,
	Redirect: (p: any) => {
		const { Text } = require('react-native');
		return <Text>{JSON.stringify(p.href)}</Text>;
	},
}));
jest.mock('@/lib/api', () => ({ apiJson: jest.fn(async () => ({ posts: [], next_offset: null })) }));
jest.mock('@/lib/safety', () => ({ onBlockChange: () => () => {} }));
const mockDeck: Record<string, any> = {};
jest.mock('@/components/DeckFeed', () => ({
	__esModule: true,
	default: (p: any) => {
		Object.assign(mockDeck, p);
		return null;
	},
}));
jest.mock('@/components/BarFeed', () => ({ __esModule: true, default: () => null }));
jest.mock('expo-image', () => {
	const { View } = require('react-native');
	const Image = (props: any) => <View {...props} />;
	Image.prefetch = async () => true;
	return { Image };
});
jest.mock('@expo/vector-icons', () => ({ FontAwesome6: () => null }));
jest.mock('react-native-safe-area-context', () => ({ useSafeAreaInsets: () => ({ top: 0, bottom: 0 }) }));
jest.mock('@/services/feedService', () => ({
	...jest.requireActual('@/services/feedService'),
	getFeedProfile: jest.fn(),
}));

import { getFeedProfile } from '@/services/feedService';
import FeedScreen from '@/app/(tabs)/feed';
import SharedPost from '@/app/p/[id]';

const flush = () => act(async () => new Promise(resolve => setTimeout(resolve, 0)));
beforeEach(() => {
	jest.clearAllMocks();
	for (const k of Object.keys(mockDeck)) delete mockDeck[k];
});

test('the link screen sends the post on to the feed', async () => {
	mockParams = { id: 'p1' };
	const view = await render(<SharedPost />);
	expect(view.getByText(JSON.stringify({ pathname: '/feed', params: { post: 'p1' } }))).toBeTruthy();
});

test("the feed opens the linked post's deck, once", async () => {
	mockParams = { post: 'p1' };
	const profile = { user: { first_name: 'Bob' }, posts: [], tappedPostId: 'p1', mine: false };
	(getFeedProfile as jest.Mock).mockResolvedValue(profile);
	await render(<FeedScreen />);
	await flush();
	expect(getFeedProfile).toHaveBeenCalledWith('p1', { hideInPlay: true });
	expect(mockDeck.visible).toBe(true);
	expect(mockDeck.prefetchedProfile).toBe(profile);
	expect(mockRouter.setParams).toHaveBeenCalledWith({ post: undefined });
});

test('your own post goes to your profile', async () => {
	mockParams = { post: 'p1' };
	(getFeedProfile as jest.Mock).mockResolvedValue({ user: {}, posts: [], tappedPostId: 'p1', mine: true });
	await render(<FeedScreen />);
	await flush();
	expect(mockRouter.navigate).toHaveBeenCalledWith('/profile');
	expect(mockDeck.visible).toBeFalsy();
});

test("a post that's gone says so", async () => {
	mockParams = { post: 'gone' };
	const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => {});
	(getFeedProfile as jest.Mock).mockRejectedValue(new Error('404'));
	await render(<FeedScreen />);
	await flush();
	expect(alert).toHaveBeenCalledWith('No longer available', "That item isn't on Win-Win any more.");
});
