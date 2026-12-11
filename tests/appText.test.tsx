// components/AppText.tsx: text grows with the phone's text size, up to a cap.
import React from 'react';
import { render, screen } from '@testing-library/react-native';
import { Text, TextInput, MAX_FONT_SCALE } from '@/components/AppText';

test('text and inputs cap how far they grow, unless told otherwise', async () => {
	await render(
		<>
			<Text>Capped</Text>
			<Text maxFontSizeMultiplier={2}>Own cap</Text>
			<TextInput placeholder="Email" />
		</>,
	);
	expect(screen.getByText('Capped').props.maxFontSizeMultiplier).toBe(MAX_FONT_SCALE);
	expect(screen.getByText('Own cap').props.maxFontSizeMultiplier).toBe(2);
	expect(screen.getByPlaceholderText('Email').props.maxFontSizeMultiplier).toBe(MAX_FONT_SCALE);
});
