import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type {
  SupportedCurrency,
  SupportedLanguage,
  ThemeMode,
} from '../shared/types/common';

interface PreferencesState {
  theme: ThemeMode;
  language: SupportedLanguage;
  currency: SupportedCurrency;
  setTheme: (theme: ThemeMode) => void;
  toggleTheme: () => void;
  setLanguage: (language: SupportedLanguage) => void;
  setCurrency: (currency: SupportedCurrency) => void;
}

export const usePreferencesStore = create<PreferencesState>()(
  persist(
    (set) => ({
      theme: 'light',
      language: 'en',
      currency: 'UZS',
      setTheme: (theme) => set({ theme }),
      toggleTheme: () =>
        set((state) => ({
          theme: state.theme === 'light' ? 'dark' : 'light',
        })),
      setLanguage: (language) => set({ language }),
      setCurrency: (currency) => set({ currency }),
    }),
    {
      name: 'salaryflow-preferences',
    }
  )
);
