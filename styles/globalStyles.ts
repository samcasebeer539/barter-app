// Global Fonts
export const globalFonts = {
	regular: 'Roboto-Regular',

	bold: 'RobotoCondensed-SemiBold',
	extrabold: 'Michel',
};

// Color Palette
export const colors = {
	// Trade Action Colors
	actions: {
		offer: '#FFA600',
		trade: '#ff3a86',
		query: '#2b92ff', //ab57ff  ff3a86 ff31dd
		counter: '#ff7513',

		decline: '#ff3232',
		accept: '#00e582',
		location: '#ff46e0',
		time: '#00e4e8',
		verify: '#a662ff',
		wait: '#372788',
		stall: '#fb4921',
		rescind: '#ff3232',
		review: '#FFA600',
	},

	// Post Type Colors
	cardTypes: {
		service: '#ff3a86', // location now
		good: '#FFA600', // this is now trade color
		user: '#1686ff',
		times: '#2fff00',
		locations: '#FFA600',
	},

	// UI Element Colors
	ui: {
		secondary: '#372788', // 270e96 Secondary button color (purple-grey) 5c5579  4a4468 372788
		secondarydisabled: '#9084ec',
		cardsecondary: '#7161eb',
		carddisabled: '#c0b9f7', // Disabled controls on cards (lighter cardsecondary), mainly edit mode; the photo dots not shown
		cardplaceholder: '#f1effd', // Where a card's photo goes when there's none (faintest cardsecondary)
		card: '#ffffff', // Card faces
		switchOn: '#30C759', // Settings toggles (iOS green)
		switchOff: '#3e3e3e',
		link: '#4DA3FF', // Text links (settings)
		buttonPrimary: '#e99700', // Primary action button (used for YOUR TURN)
		background: '#000000', // Main app background
	},

	// Text Colors
	text: {
		primary: '#FFFFFF', // Primary text
		secondary: '#E0E0E0', // Secondary text
		white: '#fff', // Pure white
		black: '#000', // Text on cards, and icons on a filled (colored) button
	},
};

// Sizes shared across screens
export const layout = {
	// The tab bar floats over the bottom of every tab, this tall on every phone;
	// bars and buttons that sit on it leave this much room under them.
	tabBarHeight: 72,
	// Space between the icons in a card's header (and its other icon rows).
	cardIconGap: 6,
};
