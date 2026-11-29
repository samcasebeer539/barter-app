// app/(auth)/legal.tsx: the Terms or the Privacy Policy, before signing in.
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react-native';

const mockNav = { params: {} as Record<string, string>, back: jest.fn() };
jest.mock('expo-router', () => ({
  useLocalSearchParams: () => mockNav.params,
  useRouter: () => ({ back: mockNav.back }),
}));

jest.mock('react-native-safe-area-context', () => ({ useSafeAreaInsets: () => ({ top: 0, bottom: 0 }) }));

import LegalScreen from '@/app/(auth)/legal';
import legal from '@/config/legal.json';

test.each([
  ['terms', 'TERMS AND CONDITIONS', legal.terms],
  ['privacy', 'PRIVACY POLICY', legal.privacy],
])('?doc=%s shows the whole document', async (doc, title, sections) => {
  mockNav.params = { doc };
  await render(<LegalScreen />);
  expect(screen.getByText(title)).toBeTruthy();
  expect(screen.getByText(`Effective ${legal.effectiveDate}`)).toBeTruthy();
  for (const s of sections) expect(screen.getByText(s.heading)).toBeTruthy();
});

test('the header goes back', async () => {
  mockNav.params = { doc: 'terms' };
  await render(<LegalScreen />);
  await fireEvent.press(screen.getByLabelText('Back'));
  expect(mockNav.back).toHaveBeenCalled();
});
