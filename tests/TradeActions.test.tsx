// components/TradeActions.tsx: the action wheel every deck uses. Which
// buttons can be tapped, what they show, and the confirm arrow.
import React from 'react';
import { render, screen, fireEvent, within, act } from '@testing-library/react-native';

// Icons render as text ("icon:circle") so tests can see which one shows.
jest.mock('@expo/vector-icons', () => {
	const { Text: MockText } = require('react-native');
	return { FontAwesome6: ({ name }: { name: string }) => <MockText>{`icon:${name}`}</MockText> };
});

import TradeActions from '@/components/TradeActions';
import { getActionConfig, TradeActionType } from '@/config/tradeConfig';

const config = (...types: TradeActionType[]) => types.map(t => getActionConfig(t)!);

async function setup(props: Partial<React.ComponentProps<typeof TradeActions>> = {}) {
	const handlers = {
		onActionSelected: jest.fn(),
		onQueryPostSelect: jest.fn(),
		onQueryPostDeselect: jest.fn(),
	};
	await render(
		<TradeActions
			actions={config('query', 'offer')}
			activeActionType={null}
			isReady={false}
			selectedCount={0}
			topCardIsSelected={false}
			isQueryMode={false}
			queryPostSelected={false}
			{...handlers}
			{...props}
		/>,
	);
	return handlers;
}

// The wheel repeats every action; the first copy of the action on top is
// the live one.
const button = (type: string) => screen.getAllByTestId(`action-${type}`)[0];
const icons = (type: string) =>
	within(button(type))
		.queryAllByText(/^icon:/)
		.map(n => (n.props.children as string).slice(5));

afterEach(() => jest.useRealTimers());

// ── QUERY ────────────────────────────────────────────────────────────────────

test('query: tap arms it and tags the post on top', async () => {
	const h = await setup();
	expect(icons('query')).toEqual(['circle']);
	await fireEvent.press(button('query'));
	expect(h.onActionSelected).toHaveBeenCalledWith({ actionType: 'query', subAction: 'write' });
	expect(h.onQueryPostSelect).toHaveBeenCalled();
});

test('query while armed: shows the question icon, tap closes it', async () => {
	const h = await setup({ activeActionType: 'query' });
	expect(icons('query')).toEqual(['circle-question']);
	await fireEvent.press(button('query'));
	expect(h.onQueryPostDeselect).toHaveBeenCalled();
	expect(h.onActionSelected).toHaveBeenCalledWith({ actionType: 'query', subAction: 'write' });
});

test('query with no post on top: no icon, and tapping does nothing', async () => {
	const h = await setup({ queryBlocked: true });
	expect(icons('query')).toEqual([]);
	await fireEvent.press(button('query'));
	expect(h.onActionSelected).not.toHaveBeenCalled();
});

test('an open question box can still be closed after the top card stops being a post', async () => {
	const h = await setup({ queryBlocked: true, activeActionType: 'query' });
	expect(icons('query')).toEqual(['circle-question']);
	await fireEvent.press(button('query'));
	expect(h.onQueryPostDeselect).toHaveBeenCalled();
});

// ── select actions ───────────────────────────────────────────────────────────

test('offer: a circle that turns into a check once the top card is picked', async () => {
	await setup({ actions: config('offer'), activeActionType: 'offer', topCardIsSelected: false });
	expect(icons('offer')).toEqual(['circle']);
	await screen.unmount();
	await setup({ actions: config('offer'), activeActionType: 'offer', topCardIsSelected: true });
	expect(icons('offer')).toEqual(['circle-check']);
});

test('offer on a user or location card: no icon, no tap', async () => {
	const h = await setup({ actions: config('offer'), blockedActionTypes: ['offer'] });
	expect(icons('offer')).toEqual([]);
	await fireEvent.press(button('offer'));
	expect(h.onActionSelected).not.toHaveBeenCalled();
});

test('barter shows how many posts are picked; blocked hides the count too', async () => {
	await setup({ actions: config('barter'), selectedCount: 3 });
	expect(within(button('barter')).getByText('03')).toBeTruthy();
	await screen.unmount();
	await setup({ actions: config('barter'), selectedCount: 3, blockedActionTypes: ['barter'] });
	expect(within(button('barter')).queryByText('03')).toBeNull();
	expect(icons('barter')).toEqual([]);
});

test('add / subtract: plus / minus icons, blocked when the top card is not a post', async () => {
	await setup({ actions: config('add', 'subtract') });
	expect(icons('add')).toEqual(['circle-plus']);
	await screen.unmount();
	const h = await setup({ actions: config('add'), blockedActionTypes: ['add'] });
	expect(icons('add')).toEqual([]);
	await fireEvent.press(button('add'));
	expect(h.onActionSelected).not.toHaveBeenCalled();
});

test('only the action on top of the wheel can be tapped', async () => {
	const h = await setup({ actions: config('query', 'stall') });
	await fireEvent.press(button('stall')); // stall is second: not on top
	expect(h.onActionSelected).not.toHaveBeenCalled();
});

// ── confirm arrow ────────────────────────────────────────────────────────────

test('the arrow is off until the action on top is armed and ready', async () => {
	const h = await setup({ actions: config('stall'), activeActionType: 'stall', isReady: false });
	await fireEvent.press(screen.getByTestId('confirm-arrow'));
	expect(h.onActionSelected).not.toHaveBeenCalled();
});

test('the arrow sends the move once, even on a double tap', async () => {
	const h = await setup({ actions: config('stall'), activeActionType: 'stall', isReady: true });
	await fireEvent.press(screen.getByTestId('confirm-arrow'));
	await fireEvent.press(screen.getByTestId('confirm-arrow'));
	expect(h.onActionSelected).toHaveBeenCalledTimes(1);
	expect(h.onActionSelected).toHaveBeenCalledWith({ actionType: 'stall', subAction: 'select' });
});

// ── timers ───────────────────────────────────────────────────────────────────

test("decline counts down to the server's turn deadline", async () => {
	jest.useFakeTimers({ now: new Date('2026-11-27T12:00:00Z') });
	await setup({ actions: config('decline'), turnDeadline: '2026-11-27T13:30:05Z' });
	expect(within(button('decline')).getByText('01:30:05')).toBeTruthy();
	await act(async () => {
		jest.advanceTimersByTime(5000);
	});
	expect(within(button('decline')).getByText('01:30:00')).toBeTruthy();
});

test('wait shows just the clock when there is no turn clock (agreed deals)', async () => {
	await setup({ actions: config('wait'), noTurnClock: true });
	expect(within(button('wait')).queryByText(/\d\d:\d\d:\d\d/)).toBeNull();
	expect(icons('wait')).toEqual(['clock']);
});

// ── RESCIND ──────────────────────────────────────────────────────────────────

test('rescind: no count, counts down in days to when the offer on top runs out', async () => {
	jest.useFakeTimers({ now: new Date('2026-11-27T12:00:00Z') });
	const h = await setup({ actions: config('rescind'), rescindDeadline: '2027-02-25T12:00:00Z', selectedCount: 1 });
	expect(within(button('rescind')).getByText('90 DAYS')).toBeTruthy();
	expect(within(button('rescind')).queryByText('01')).toBeNull(); // no count
	await fireEvent.press(button('rescind'));
	expect(h.onActionSelected).toHaveBeenCalledWith({ actionType: 'rescind', subAction: 'write' });
});

test('rescind: armed on the offer on top it fills; under 3 days left it shows hours', async () => {
	jest.useFakeTimers({ now: new Date('2026-11-27T12:00:00Z') });
	await setup({
		actions: config('rescind'),
		activeActionType: 'rescind',
		topCardIsSelected: true,
		rescindDeadline: '2026-11-29T13:30:05Z',
	});
	expect(within(button('rescind')).getByText('49:30:05')).toBeTruthy();
	expect(button('rescind').props.accessibilityState).toMatchObject({ selected: true });
});

test('rescind with nothing on top, or no deadline: just the clock, no tap', async () => {
	await setup({ actions: config('rescind'), blockedActionTypes: ['rescind'], rescindDeadline: '2027-02-25T12:00:00Z' });
	expect(within(button('rescind')).queryByText(/DAYS|\d\d:\d\d/)).toBeNull();
	expect(button('rescind')).toBeDisabled();
});

// ── ids for the end-to-end tests (.maestro/) ─────────────────────────────────

test('exactly one wheel-button and wheel-next: the row in view, named for its action', async () => {
	await setup({ actions: config('query', 'offer') });
	expect(screen.getAllByTestId('wheel-button')).toHaveLength(1);
	expect(screen.getByTestId('wheel-next')).toHaveProp('accessibilityLabel', 'QUERY');
	// Scrolled one row down: OFFER is in view.
	let wheel: any = screen.getByTestId('wheel-next');
	while (wheel && !wheel.props.onScroll) wheel = wheel.parent;
	await act(async () => {
		fireEvent.scroll(wheel, { nativeEvent: { contentOffset: { y: 54 * 3 } } });
	});
	expect(screen.getAllByTestId('wheel-next')).toHaveLength(1);
	expect(screen.getByTestId('wheel-next')).toHaveProp('accessibilityLabel', 'OFFER');
});

test("the wheel's action names don't grow with the phone's text size", async () => {
	await setup();
	for (const name of screen.getAllByText('OFFER')) expect(name.props.maxFontSizeMultiplier).toBe(1);
});

// ── never runs off the end ───────────────────────────────────────────────────

describe('the endless wheel', () => {
	const { ScrollView } = require('react-native');
	const ITEM = 54;
	let scrollTo: jest.SpyInstance;
	beforeEach(() => {
		jest.useFakeTimers();
		scrollTo = jest.spyOn(ScrollView.prototype, 'scrollTo').mockImplementation(() => {});
	});
	afterEach(() => {
		scrollTo.mockRestore();
		jest.useRealTimers();
	});
	const at = (row: number) =>
		fireEvent.scroll(screen.getByTestId('action-wheel'), { nativeEvent: { contentOffset: { y: row * ITEM } } });
	// The wheel scrolls itself to its starting row just after it appears.
	const ready = async () => {
		await setup(); // 2 actions: 20 rows
		await act(async () => jest.advanceTimersByTime(150));
		scrollTo.mockClear();
	};

	test('tapping near the end jumps back to the middle first, keeping the same action', async () => {
		await ready();
		await at(19); // the very last row: the old wheel stuck here
		scrollTo.mockClear();
		await fireEvent.press(screen.getByTestId('wheel-next'));
		expect(scrollTo.mock.calls.map(([a]) => a)).toEqual([
			{ y: 11 * ITEM, animated: false }, // same action (19 % 2), middle copy
			{ y: 12 * ITEM, animated: true }, // then the step
		]);
	});

	test('in the middle, a tap just steps', async () => {
		await ready();
		await at(10);
		scrollTo.mockClear();
		await fireEvent.press(screen.getByTestId('wheel-next'));
		expect(scrollTo.mock.calls.map(([a]) => a)).toEqual([{ y: 11 * ITEM, animated: true }]);
	});

	test('a swipe that ends near the start is moved back to the middle', async () => {
		await ready();
		await fireEvent(screen.getByTestId('action-wheel'), 'momentumScrollEnd', {
			nativeEvent: { contentOffset: { y: 1 * ITEM } },
		});
		expect(scrollTo).toHaveBeenCalledWith({ y: 11 * ITEM, animated: false });
	});
});

// ── the hint ─────────────────────────────────────────────────────────────────

describe('hint', () => {
	const { ScrollView } = require('react-native');
	const ITEM = 54;
	let scrollTo: jest.SpyInstance;
	beforeEach(() => {
		jest.useFakeTimers();
		scrollTo = jest.spyOn(ScrollView.prototype, 'scrollTo').mockImplementation(() => {});
	});
	afterEach(() => {
		scrollTo.mockRestore();
		jest.useRealTimers();
	});
	const steps = () => scrollTo.mock.calls.filter(([arg]) => arg?.animated).length;

	test('steps the wheel on twice by itself, then stops', async () => {
		await setup({ hint: true });
		await act(async () => jest.advanceTimersByTime(4000));
		expect(steps()).toBe(2);
		expect(scrollTo.mock.calls.find(([arg]) => arg?.animated)[0].y % ITEM).toBe(0);
	});

	test('a touch on the wheel stops it', async () => {
		await setup({ hint: true });
		await act(async () => jest.advanceTimersByTime(2500)); // the first step
		fireEvent(screen.getByTestId('wheel-button'), 'touchStart');
		await act(async () => jest.advanceTimersByTime(4000));
		expect(steps()).toBe(1);
	});

	test('off unless asked for', async () => {
		await setup();
		await act(async () => jest.advanceTimersByTime(4000));
		expect(steps()).toBe(0);
	});
});
