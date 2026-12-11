// lib/deckSwipe.ts: which touches swipe a deck and which scroll the page.
import { isSidewaysSwipe } from '@/lib/deckSwipe';

const at = (degrees: number, distance = 40) => {
	const r = (degrees * Math.PI) / 180;
	return isSidewaysSwipe(Math.cos(r) * distance, -Math.sin(r) * distance);
};

test('a thumb arcing up to 40° off horizontal still swipes, either way', () => {
	for (const angle of [0, 15, 30, 40]) {
		expect(at(angle)).toBe(true);
		expect(at(180 - angle)).toBe(true); // leftwards
		expect(at(-angle)).toBe(true); // arcing down
	}
});

test('steeper than 45° is scrolling', () => {
	for (const angle of [50, 70, 90, 110, 135, -60]) expect(at(angle)).toBe(false);
});

test('the first jittery points decide nothing', () => {
	expect(isSidewaysSwipe(5, 0)).toBe(false);
	expect(isSidewaysSwipe(7, 0)).toBe(true);
});
