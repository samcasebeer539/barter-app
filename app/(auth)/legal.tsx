// The Terms or the Privacy Policy, readable before signing in (linked from
// the sign-up agreement). ?doc=terms or ?doc=privacy. Settings shows the
// same text in its dropdowns; both come from config/legal.json.
import React from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { FontAwesome6 } from '@expo/vector-icons';
import legal from '@/config/legal.json';
import { colors, globalFonts } from '@/styles/globalStyles';

export default function LegalScreen() {
  const { doc } = useLocalSearchParams<{ doc?: string }>();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const isPrivacy = doc === 'privacy';
  const title = isPrivacy ? 'PRIVACY POLICY' : 'TERMS AND CONDITIONS';
  const sections = isPrivacy ? legal.privacy : legal.terms;

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <TouchableOpacity
        style={styles.header}
        onPress={() => router.back()}
        accessibilityRole="button"
        accessibilityLabel="Back"
      >
        <Text style={styles.title}>{title}</Text>
        <FontAwesome6 name="circle-chevron-left" size={22} color="#fff" />
      </TouchableOpacity>
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + 32 }]}>
        <Text style={styles.effective}>Effective {legal.effectiveDate}</Text>
        {sections.map(section => (
          <React.Fragment key={section.heading}>
            <Text style={styles.heading}>{section.heading}</Text>
            <Text style={styles.text}>{section.body}</Text>
          </React.Fragment>
        ))}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.ui.background },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginHorizontal: 12,
    marginTop: 8,
    paddingHorizontal: 16,
    height: 44,
    borderRadius: 2,
    backgroundColor: colors.ui.secondary,
  },
  title: { color: '#fff', fontSize: 20, fontFamily: globalFonts.bold },
  body: { paddingHorizontal: 28, paddingTop: 12 },
  effective: { color: colors.ui.secondarydisabled, fontSize: 16, fontFamily: globalFonts.regular },
  heading: { color: '#fff', fontSize: 18, fontFamily: globalFonts.bold, marginTop: 16, marginBottom: 8 },
  text: { color: '#ddd', fontSize: 16, lineHeight: 24, fontFamily: globalFonts.regular },
});
