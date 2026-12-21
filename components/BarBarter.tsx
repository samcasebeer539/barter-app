import { View, StyleSheet, TouchableOpacity, useWindowDimensions } from 'react-native';
import { Text } from '@/components/AppText';
import { useState } from 'react';
import { globalFonts, colors, layout } from '../styles/globalStyles';

export interface TabCounts {
	open: number;
	barter: number;
	close: number;
}

// BARTER's fixed width, and the bar's side padding and gap between buttons.
const MIDDLE_WIDTH = 126;
const BAR_PADDING = 12;
const BAR_GAP = 4;
const shown = (n: number) => String(Math.min(n, 99));

interface OffersTradesDealsBarProps {
	onQueriesPress?: () => void;
	onOffersPress?: () => void;
	onTradesPress?: () => void;
	onDealsPress?: () => void;
	counts?: TabCounts;
	/** Which tab is selected (the screen owns it, so it can change it). */
	active?: 'open' | 'barter' | 'close';
}

export default function OffersTradesDealsBar({
	onQueriesPress,
	onOffersPress,
	onTradesPress,
	onDealsPress,
	counts,
	active: activeProp,
}: OffersTradesDealsBarProps) {
	const [ownActive, setActive] = useState<'open' | 'barter' | 'close'>('open');
	const active = activeProp ?? ownActive;
	// OPEN and CLOSE get exactly the same width, so BARTER is centered no
	// matter how long each label and count is.
	const { width } = useWindowDimensions();
	const sideWidth = (width - BAR_PADDING * 2 - BAR_GAP * 2 - MIDDLE_WIDTH) / 2;

	const handleOffers = () => {
		setActive('open');
		onOffersPress?.();
	};

	const handleTrades = () => {
		setActive('barter');
		onTradesPress?.();
	};

	const handleDeals = () => {
		setActive('close');
		onDealsPress?.();
	};

	const count = (tab: keyof TabCounts) =>
		counts && (
			<Text
				testID={`tab-count-${tab}`}
				style={[styles.buttonText, { color: counts[tab] > 0 ? colors.text.white : colors.ui.secondarydisabled }]}
			>
				{shown(counts[tab])}
			</Text>
		);

	return (
		<View style={styles.topBarContainer}>
			<TouchableOpacity
				accessibilityRole="tab"
				accessibilityState={{ selected: active === 'open' }}
				testID="barter-tab-open"
				style={[styles.queriesButton, { width: sideWidth }]}
				onPress={handleOffers}
			>
				<Text
					style={[styles.buttonText, { color: active === 'open' ? colors.text.white : colors.ui.secondarydisabled }]}
				>
					OPEN
				</Text>
				{count('open')}
			</TouchableOpacity>

			<TouchableOpacity
				accessibilityRole="tab"
				accessibilityState={{ selected: active === 'barter' }}
				testID="barter-tab-barter"
				style={styles.tradesButton}
				onPress={handleTrades}
			>
				<Text
					style={[styles.buttonText, { color: active === 'barter' ? colors.text.white : colors.ui.secondarydisabled }]}
				>
					BARTER
				</Text>
				{count('barter')}
			</TouchableOpacity>

			<TouchableOpacity
				accessibilityRole="tab"
				accessibilityState={{ selected: active === 'close' }}
				testID="barter-tab-close"
				style={[styles.dealsButton, { width: sideWidth }]}
				onPress={handleDeals}
			>
				<Text
					style={[styles.buttonText, { color: active === 'close' ? colors.text.white : colors.ui.secondarydisabled }]}
				>
					CLOSE
				</Text>
				{count('close')}
			</TouchableOpacity>
		</View>
	);
}

const styles = StyleSheet.create({
	topBarContainer: {
		backgroundColor: colors.ui.background,
		position: 'absolute',
		bottom: 0,
		left: 0,
		right: 0,
		flexDirection: 'row',
		justifyContent: 'space-between',
		paddingHorizontal: BAR_PADDING,
		zIndex: 10,
		paddingBottom: layout.tabBarHeight,
		paddingTop: 8,
		gap: BAR_GAP,
		borderTopLeftRadius: 34,
		borderTopRightRadius: 34,
	},
	queriesButton: {
		height: 36,
		borderTopLeftRadius: 22,
		borderTopRightRadius: 2,
		borderBottomLeftRadius: 2,
		borderBottomRightRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'space-between',
		paddingHorizontal: 12,
		alignItems: 'center',
		flexDirection: 'row',
		gap: 8,
	},
	offersButton: {
		flex: 1,
		height: 36,
		borderTopLeftRadius: 22,
		borderTopRightRadius: 2,
		borderBottomLeftRadius: 2,
		borderBottomRightRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'center',
		alignItems: 'center',
	},
	tradesButton: {
		width: MIDDLE_WIDTH,
		height: 36,
		borderTopLeftRadius: 2,
		borderTopRightRadius: 2,
		borderBottomLeftRadius: 2,
		borderBottomRightRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'space-between',
		paddingHorizontal: 12,
		alignItems: 'center',
		flexDirection: 'row',
		gap: 8,
	},
	dealsButton: {
		height: 36,
		borderTopLeftRadius: 2,
		borderTopRightRadius: 22,
		borderBottomLeftRadius: 2,
		borderBottomRightRadius: 2,
		backgroundColor: colors.ui.secondary,
		justifyContent: 'space-between',
		paddingHorizontal: 12,
		alignItems: 'center',
		flexDirection: 'row',
		gap: 8,
	},
	buttonText: {
		fontSize: 20,
		color: colors.actions.offer,
		fontFamily: globalFonts.bold,
	},
});
