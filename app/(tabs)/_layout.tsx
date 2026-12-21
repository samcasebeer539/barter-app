import { Tabs } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { View, StyleSheet, TouchableOpacity } from 'react-native';
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { colors, globalFonts, layout } from '@/styles/globalStyles';

function TabBarBackground() {
	return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: colors.ui.background }]} />;
}

export default function TabsLayout() {
	// The fonts are loaded by the root layout (app/_layout.tsx) before anything shows.
	return (
		<SafeAreaProvider>
			<Tabs
				screenOptions={{
					sceneStyle: { backgroundColor: colors.ui.background },
					tabBarActiveTintColor: colors.text.white,
					tabBarInactiveTintColor: colors.ui.secondarydisabled,

					tabBarStyle: {
						backgroundColor: 'transparent',
						borderTopWidth: 0,
						height: layout.tabBarHeight,
						paddingBottom: 0,
						paddingTop: 0,
						position: 'absolute',
						bottom: 0,
					},

					tabBarBackground: () => <TabBarBackground />,
					tabBarShowLabel: false,
					headerShown: false,
					tabBarButton: props => {
						const {
							children,
							onPress,
							onLongPress,
							testID,
							accessibilityLabel,
							accessibilityRole,
							accessibilityState,
						} = props as any;

						// Just the path: a shared link opens the feed at /feed?post=…,
						// and that tab still gets the left button's shape.
						const path = String(props.href ?? '').split('?')[0];
						const isFirst = path === '/feed';
						const isLast = path === '/profile';
						const isMiddle = path === '/barter';

						return (
							<TouchableOpacity
								onPress={onPress}
								onLongPress={onLongPress}
								testID={testID}
								accessibilityLabel={accessibilityLabel}
								accessibilityRole={accessibilityRole}
								accessibilityState={accessibilityState}
								style={[
									styles.tabButton,
									isFirst && styles.leftButton,
									isLast && styles.rightButton,
									isMiddle && styles.middleButton,
								]}
							>
								{children}
							</TouchableOpacity>
						);
					},
				}}
			>
				<Tabs.Screen
					name="feed"
					options={{
						tabBarButtonTestID: 'tab-feed',
						tabBarAccessibilityLabel: 'Feed',
						tabBarIcon: ({ color }) => (
							<FontAwesome6 name="magnifying-glass" size={22} color={color} style={{ marginTop: 0 }} />
						),
					}}
				/>
				<Tabs.Screen
					name="barter"
					options={{
						tabBarButtonTestID: 'tab-barter',
						tabBarAccessibilityLabel: 'Barter',
						tabBarIcon: ({ color }) => (
							<FontAwesome6 name="arrow-right-arrow-left" size={22} color={color} style={{ marginTop: 0 }} />
						),
					}}
				/>
				<Tabs.Screen
					name="profile"
					options={{
						tabBarButtonTestID: 'tab-profile',
						tabBarAccessibilityLabel: 'Profile',
						tabBarIcon: ({ color }) => (
							<FontAwesome6 name="user-circle" size={22} color={color} style={{ marginTop: 0 }} />
						),
					}}
				/>
			</Tabs>
		</SafeAreaProvider>
	);
}

const styles = StyleSheet.create({
	tabButton: {
		flex: 1,
		backgroundColor: colors.ui.secondary,
		marginHorizontal: 2,
		justifyContent: 'center',
		alignItems: 'center',

		height: 44,
		marginTop: 8,
		marginBottom: 20,
	},
	leftButton: {
		borderTopLeftRadius: 2,
		borderBottomLeftRadius: 32,
		borderTopRightRadius: 2,
		borderBottomRightRadius: 2,
		marginLeft: 12,
	},
	middleButton: {
		borderTopRightRadius: 2,
		borderBottomRightRadius: 2,
		borderTopLeftRadius: 2,
		borderBottomLeftRadius: 2,
	},
	rightButton: {
		borderTopRightRadius: 2,
		borderBottomRightRadius: 32,
		borderTopLeftRadius: 2,
		borderBottomLeftRadius: 2,
		marginRight: 12,
	},
	actionButtonText: {
		fontSize: 22,
		fontFamily: globalFonts.bold,
		bottom: 14,
	},
});
