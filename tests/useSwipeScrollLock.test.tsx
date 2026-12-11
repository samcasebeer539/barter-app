// hooks/useSwipeScrollLock.ts: a deck swipe never nudges the page.
import { renderHook, act } from '@testing-library/react-native';
import { useSwipeScrollLock } from '@/hooks/useSwipeScrollLock';

async function setup() {
	const scrollTo = jest.fn();
	const scrollRef = { current: { scrollTo } } as any;
	const scrollY = { current: 300 };
	const hook = await renderHook(() => useSwipeScrollLock(scrollRef, scrollY));
	return { hook, scrollTo, scrollY };
}

test('a swipe that scrolled the page a little puts it back and pauses scrolling', async () => {
	const { hook, scrollTo, scrollY } = await setup();
	await act(async () => hook.result.current.onTouchStart());
	scrollY.current = 306; // the angled start of the swipe scrolled the page
	await act(async () => hook.result.current.disableScroll());
	expect(scrollTo).toHaveBeenCalledWith({ y: 300, animated: true });
	expect(hook.result.current.scrollEnabled).toBe(false);
	await act(async () => hook.result.current.enableScroll());
	expect(hook.result.current.scrollEnabled).toBe(true);
});

test("a swipe that didn't move the page leaves it alone", async () => {
	const { hook, scrollTo } = await setup();
	await act(async () => hook.result.current.onTouchStart());
	await act(async () => hook.result.current.disableScroll());
	expect(scrollTo).not.toHaveBeenCalled();
});
