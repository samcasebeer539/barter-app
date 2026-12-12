// lib/meetup.ts: an agreed meetup into the calendar, Maps, or a message.
jest.mock('expo-calendar/legacy', () => ({ createEventInCalendarAsync: jest.fn(async () => ({ action: 'saved' })) }));
import { Linking, Share } from 'react-native';
import { createEventInCalendarAsync } from 'expo-calendar/legacy';
import {
	addToCalendar,
	calendarEvent,
	directionsLink,
	mapsLink,
	openDirections,
	shareMessage,
	shareWithFriend,
} from '@/lib/meetup';

const meetup = {
	place: { id: 'l1', name: 'Main St Library', description: 'Front steps', latitude: 36.97, longitude: -122.03 },
	at: '2026-12-13T22:00:00Z',
	label: 'Sat, Dec 13 2:00 PM',
	partnerName: 'Bob S.',
	youGive: ['Lamp'],
	youGet: ['Chair', 'Desk'],
};

test('map links point at the spot', () => {
	expect(mapsLink(meetup.place)).toBe('https://maps.apple.com/?ll=36.97,-122.03&q=Main%20St%20Library');
	expect(directionsLink(meetup.place)).toBe('https://maps.apple.com/?daddr=36.97,-122.03&q=Main%20St%20Library');
});

test('the calendar event: who, where, a half hour from the agreed time, and the items', () => {
	const event = calendarEvent(meetup)!;
	expect(event.title).toBe('Win-Win trade with Bob S.');
	expect(event.startDate.toISOString()).toBe('2026-12-13T22:00:00.000Z');
	expect(event.endDate.toISOString()).toBe('2026-12-13T22:30:00.000Z');
	expect(event.location).toBe('Main St Library (Front steps)');
	expect(event.notes).toBe(
		'You give: Lamp\nYou get: Chair, Desk\nhttps://maps.apple.com/?ll=36.97,-122.03&q=Main%20St%20Library',
	);
	expect(calendarEvent({ ...meetup, at: undefined })).toBeNull(); // older trades saved no moment
});

test('the message to a friend says who, when, where, with a map', () => {
	expect(shareMessage(meetup)).toBe(
		"I'm meeting Bob S. from Win-Win Sat, Dec 13 2:00 PM at Main St Library (Front steps) for a trade. Map: https://maps.apple.com/?ll=36.97,-122.03&q=Main%20St%20Library",
	);
});

test('the buttons open the calendar sheet, Maps, and the share sheet', async () => {
	const openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
	const share = jest.spyOn(Share, 'share').mockResolvedValue({ action: 'sharedAction' } as any);
	await addToCalendar(meetup);
	expect(createEventInCalendarAsync).toHaveBeenCalledWith(
		expect.objectContaining({ title: 'Win-Win trade with Bob S.' }),
	);
	await openDirections(meetup);
	expect(openURL).toHaveBeenCalledWith(directionsLink(meetup.place));
	await shareWithFriend(meetup);
	expect(share).toHaveBeenCalledWith({ message: shareMessage(meetup) });
});
