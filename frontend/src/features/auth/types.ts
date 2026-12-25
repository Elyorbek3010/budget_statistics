import type {
  SupportedCurrency,
  SupportedLanguage,
  ThemeMode,
} from '../../shared/types/common';

export interface UserProfile {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  preferred_language: SupportedLanguage;
  preferred_currency: SupportedCurrency;
  theme: ThemeMode;
  date_joined: string;
}

export interface AuthTokens {
  access: string;
  refresh?: string;
}

export interface AuthResponse {
  user: UserProfile;
  tokens: AuthTokens;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  password_confirm: string;
  first_name: string;
  last_name: string;
  preferred_language?: SupportedLanguage;
  preferred_currency?: SupportedCurrency;
  theme?: ThemeMode;
}

export interface ProfileUpdatePayload {
  first_name?: string;
  last_name?: string;
  preferred_language?: SupportedLanguage;
  preferred_currency?: SupportedCurrency;
  theme?: ThemeMode;
}
