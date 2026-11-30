import { View, StyleSheet, TouchableOpacity, Text } from 'react-native';
import { useState } from 'react';
import { globalFonts, colors } from '../styles/globalStyles';

export interface TabCounts {
  open: number;
  barter: number;
  close: number;
}

// Each tab's count, in its own color once there's something in it.
const COUNT_COLORS = { open: colors.actions.offer, barter: colors.actions.trade, close: colors.actions.accept };
const pad2 = (n: number) => String(Math.min(n, 99)).padStart(2, '0');

interface OffersTradesDealsBarProps {
  onQueriesPress?: () => void;
  onOffersPress?: () => void;
  onTradesPress?: () => void;
  onDealsPress?: () => void;
  counts?: TabCounts;
}

export default function OffersTradesDealsBar({
  onQueriesPress,
  onOffersPress,
  onTradesPress,
  onDealsPress,
  counts,
}: OffersTradesDealsBarProps) {
  const [active, setActive] = useState<'open' | 'barter' | 'close'>('open');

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
        style={[styles.buttonText, { color: counts[tab] > 0 ? COUNT_COLORS[tab] : colors.ui.secondarydisabled }]}
      >
        {pad2(counts[tab])}
      </Text>
    );

  return (
    <View style={styles.topBarContainer}>
      <TouchableOpacity style={styles.queriesButton} onPress={handleOffers}>
        <Text style={[styles.buttonText, { color: active === 'open' ? '#fff' : colors.ui.secondarydisabled }]}>
          OPEN
        </Text>
        {count('open')}
      </TouchableOpacity>

      <TouchableOpacity style={styles.tradesButton} onPress={handleTrades}>
        <Text style={[styles.buttonText, { color: active === 'barter' ? '#fff' : colors.ui.secondarydisabled }]}>
          BARTER
        </Text>
        {count('barter')}
      </TouchableOpacity>

      <TouchableOpacity style={styles.dealsButton} onPress={handleDeals}>
        <Text style={[styles.buttonText, { color: active === 'close' ? '#fff' : colors.ui.secondarydisabled }]}>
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
    paddingHorizontal: 12,
    zIndex: 10,
    paddingBottom: 72,
    paddingTop: 8,
    gap: 4,
    borderTopLeftRadius: 34,
    borderTopRightRadius: 34,
  },
  queriesButton: {
    // Grow from its own width: every button gets the same extra space, so
    // the gap between label and count is the same on all three.
    flexGrow: 1,
    height: 36,
    borderTopLeftRadius: 22,
    borderTopRightRadius: 2,
    borderBottomLeftRadius: 2,
    borderBottomRightRadius: 2,
    backgroundColor: colors.ui.secondary,
    justifyContent: 'space-between',
    paddingHorizontal: 14,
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
    flexGrow: 1,
    height: 36,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 2,
    borderBottomLeftRadius: 2,
    borderBottomRightRadius: 2,
    backgroundColor: colors.ui.secondary,
    justifyContent: 'space-between',
    paddingHorizontal: 14,
    alignItems: 'center',
    flexDirection: 'row',
    gap: 8,
  },
  dealsButton: {
    flexGrow: 1,
    height: 36,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 22,
    borderBottomLeftRadius: 2,
    borderBottomRightRadius: 2,
    backgroundColor: colors.ui.secondary,
    justifyContent: 'space-between',
    paddingHorizontal: 14,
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
