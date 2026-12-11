// components/AppText.tsx
//
// Text and TextInput for the app: the same as React Native's, but text grows
// at most MAX_FONT_SCALE times with the phone's text size setting (Settings →
// Display & Brightness → Text Size, and the accessibility larger sizes).
// The bars, buttons and cards have fixed heights; past this, labels clip.
// Pass maxFontSizeMultiplier to a single Text to change it there.
import React from 'react';
import { Text as RNText, TextInput as RNTextInput, TextInputProps, TextProps } from 'react-native';

export const MAX_FONT_SCALE = 1.3;

export const Text = React.forwardRef<React.ComponentRef<typeof RNText>, TextProps>((props, ref) => (
	<RNText maxFontSizeMultiplier={MAX_FONT_SCALE} {...props} ref={ref} />
));
Text.displayName = 'Text';

export const TextInput = React.forwardRef<React.ComponentRef<typeof RNTextInput>, TextInputProps>((props, ref) => (
	<RNTextInput maxFontSizeMultiplier={MAX_FONT_SCALE} {...props} ref={ref} />
));
TextInput.displayName = 'TextInput';
