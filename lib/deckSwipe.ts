// lib/deckSwipe.ts
//
// Which touches swipe a deck (components/Deck.tsx) and which scroll the page.
// A touch is the deck's swipe once it has moved GESTURE_THRESHOLD points and
// is more sideways than up/down: within 45° of horizontal, since thumbs arc
// and a natural swipe rises 30-40°. Steeper is left to page scrolling. It's
// judged after a few points, as the first ones of a touch jitter.

const GESTURE_THRESHOLD = 6;
const SIDEWAYS_RATIO = 1;

export function isSidewaysSwipe(dx: number, dy: number): boolean {
	return Math.abs(dx) > GESTURE_THRESHOLD && Math.abs(dx) > Math.abs(dy) * SIDEWAYS_RATIO;
}
