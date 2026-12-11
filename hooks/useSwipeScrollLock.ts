// hooks/useSwipeScrollLock.ts
//
// For a page that scrolls up and down with decks on it (components/Deck.tsx).
// A deck only takes a touch as a swipe after it has moved a few points
// (lib/deckSwipe.ts); a swipe at an angle has scrolled the page a little by
// then. Once the deck takes it, the page stops scrolling and goes back to
// where it was when the finger went down, so a swipe never nudges the page.
//
// On the page's ScrollView: ref, scrollEnabled, onTouchStart, and its
// onScroll keeping scrollY up to date. On each deck: onHorizontalGestureStart
// = disableScroll, onGestureEnd = enableScroll.
import { MutableRefObject, RefObject, useCallback, useRef, useState } from 'react';
import { ScrollView } from 'react-native';

export function useSwipeScrollLock(
	scrollRef: RefObject<React.ComponentRef<typeof ScrollView> | null>,
	scrollY: MutableRefObject<number>,
) {
	const [scrollEnabled, setScrollEnabled] = useState(true);
	const atTouch = useRef(0);

	const onTouchStart = useCallback(() => {
		atTouch.current = scrollY.current;
	}, [scrollY]);

	const disableScroll = useCallback(() => {
		setScrollEnabled(false);
		if (Math.abs(scrollY.current - atTouch.current) > 0.5) {
			scrollRef.current?.scrollTo({ y: atTouch.current, animated: true });
		}
	}, [scrollRef, scrollY]);

	const enableScroll = useCallback(() => setScrollEnabled(true), []);

	return { scrollEnabled, onTouchStart, disableScroll, enableScroll };
}
