// lib/meetup.ts
//
// An agreed trade's meetup, taken out of the app: into the calendar, to
// Apple Maps for directions, or to a friend (for safety: where, when, who).
// The buttons are on the agreed trade's deal summary (components/DeckTrade.tsx).
import { Linking, Share } from 'react-native';
import { createEventInCalendarAsync } from 'expo-calendar/legacy';
import { Locations } from '@/types';

export interface Meetup {
	place: Locations;
	/** The agreed time: the moment (ISO, from the server), and how it reads. */
	at?: string;
	label?: string;
	/** The other person, and what each side brings. */
	partnerName: string;
	youGive: string[];
	youGet: string[];
}

const MEETUP_MINUTES = 30;

function placeText(place: Locations) {
	return place.description ? `${place.name} (${place.description})` : place.name;
}

/** The spot on Apple Maps (opens the Maps app on an iPhone). */
export function mapsLink(place: Locations): string {
	return `https://maps.apple.com/?ll=${place.latitude},${place.longitude}&q=${encodeURIComponent(place.name)}`;
}

/** Directions there from wherever you are. */
export function directionsLink(place: Locations): string {
	return `https://maps.apple.com/?daddr=${place.latitude},${place.longitude}&q=${encodeURIComponent(place.name)}`;
}

/** What a calendar event for it holds (null without a time to put it at). */
export function calendarEvent(m: Meetup) {
	if (!m.at || Number.isNaN(Date.parse(m.at))) return null;
	const start = new Date(m.at);
	return {
		title: `Win-Win trade with ${m.partnerName}`,
		startDate: start,
		endDate: new Date(start.getTime() + MEETUP_MINUTES * 60_000),
		location: placeText(m.place),
		url: mapsLink(m.place),
		notes: [
			m.youGive.length ? `You give: ${m.youGive.join(', ')}` : '',
			m.youGet.length ? `You get: ${m.youGet.join(', ')}` : '',
			mapsLink(m.place),
		]
			.filter(Boolean)
			.join('\n'),
	};
}

/** What's sent to a friend: who you're meeting, where, when, and a map. */
export function shareMessage(m: Meetup): string {
	const when = m.label ? ` ${m.label}` : '';
	return `I'm meeting ${m.partnerName} from Win-Win${when} at ${placeText(m.place)} for a trade. Map: ${mapsLink(m.place)}`;
}

/** iOS's own "New Event" sheet, filled in: they check it and tap Add (no
 *  calendar permission needed). */
export async function addToCalendar(m: Meetup) {
	const event = calendarEvent(m);
	if (!event) return;
	await createEventInCalendarAsync(event);
}

export async function openDirections(m: Meetup) {
	await Linking.openURL(directionsLink(m.place));
}

export async function shareWithFriend(m: Meetup) {
	await Share.share({ message: shareMessage(m) });
}
