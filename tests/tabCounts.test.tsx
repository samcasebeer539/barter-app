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

test('each tab shows a two-digit count in its color, muted at zero', async () => {
  await render(<OffersTradesDealsBar counts={{ open: 3, barter: 0, close: 12 }} />);
  const open = screen.getByTestId('tab-count-open');
  expect(open).toHaveTextContent('03');
  expect(open).toHaveStyle({ color: colors.actions.offer });
  expect(screen.getByTestId('tab-count-barter')).toHaveTextContent('00');
  expect(screen.getByTestId('tab-count-barter')).toHaveStyle({ color: colors.ui.secondarydisabled });
  expect(screen.getByTestId('tab-count-close')).toHaveStyle({ color: colors.actions.accept });
});
