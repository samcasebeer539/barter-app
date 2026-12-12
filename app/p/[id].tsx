// app/p/[id].tsx
//
// A shared post link (https://winwin.samart.digital/p/<id>, or
// barterapp://p/<id> from the post's web page) opens here: on to the feed,
// which opens the post's deck (or your profile, if it's your own post).
// Signed out, the root layout sends you to log in first.
import { Redirect, useLocalSearchParams } from 'expo-router';

export default function SharedPost() {
	const { id } = useLocalSearchParams<{ id: string }>();
	return <Redirect href={{ pathname: '/feed', params: id ? { post: id } : {} }} />;
}
