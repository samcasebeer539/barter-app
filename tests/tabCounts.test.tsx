// The barter screen's tab counts: lib/tabCounts (OPEN) and the tab bar.
import React from 'react';
import { render, screen } from '@testing-library/react-native';
import { countOpenPosts } from '@/lib/tabCounts';
import OffersTradesDealsBar from '@/components/BarBarter';
import { colors } from '@/styles/globalStyles';

const item = (postId: string | null) => ({
	tradeId: 't',
	gameId: 'g',
	type: 'offer',
	post: postId ? ({ _id: postId } as any) : null,
});

test('OPEN counts each post once across the QUERIES and OFFERS decks', () => {
	const queries = [item('lamp'), item('lamp'), item('chair')];
	const offers = [item('chair'), item('vase'), item(null)];
	expect(countOpenPosts(queries, offers)).toBe(3);
	expect(countOpenPosts([], [])).toBe(0);
});

test('each tab shows a two-digit count, white on the selected tab and muted on the others', async () => {
	await render(<OffersTradesDealsBar active="open" counts={{ open: 3, barter: 0, close: 12 }} />);
	const open = screen.getByTestId('tab-count-open');
	expect(open).toHaveTextContent('03');
	expect(open).toHaveStyle({ color: '#fff' });
	expect(screen.getByTestId('tab-count-barter')).toHaveTextContent('00');
	expect(screen.getByTestId('tab-count-barter')).toHaveStyle({ color: colors.ui.secondarydisabled });
	expect(screen.getByTestId('tab-count-close')).toHaveStyle({ color: colors.ui.secondarydisabled });
});

test('OPEN and CLOSE are exactly the same width, so BARTER sits in the middle', async () => {
	const { StyleSheet } = require('react-native');
	await render(<OffersTradesDealsBar counts={{ open: 1, barter: 2, close: 3 }} />);
	const widthOf = (label: string) => {
		let node: any = screen.getByText(label);
		while (node && StyleSheet.flatten(node.props.style)?.width === undefined) node = node.parent;
		return StyleSheet.flatten(node.props.style).width;
	};
	expect(widthOf('OPEN')).toBe(widthOf('CLOSE'));
	expect(widthOf('BARTER')).toBe(126);
});
