import { create } from 'zustand';
import {
  getCurrentUserApi,
  loginApi,
  logoutApi,
  refreshSessionApi,
  registerApi,
} from '../features/auth/api/authApi';
import type {
  LoginPayload,
  RegisterPayload,
  UserProfile,
} from '../features/auth/types';
import { registerAuthBridge } from '../shared/api/client';
import { usePreferencesStore } from './usePreferencesStore';

function syncPreferencesFromUser(user: UserProfile): void {
  const prefs = usePreferencesStore.getState();
  prefs.setLanguage(user.preferred_language);
  prefs.setCurrency(user.preferred_currency);
  prefs.setTheme(user.theme);
}

interface AuthState {
  user: UserProfile | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isInitialized: boolean;
  setAccessToken: (token: string) => void;
  clearAuth: () => void;
  login: (payload: LoginPayload) => Promise<UserProfile>;
  register: (payload: RegisterPayload) => Promise<UserProfile>;
  logout: () => Promise<void>;
  fetchCurrentUser: () => Promise<UserProfile>;
  initializeSession: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  accessToken: null,
  isAuthenticated: false,
  isLoading: false,
  isInitialized: false,

  setAccessToken: (accessToken) =>
    set({
      accessToken,
      isAuthenticated: true,
    }),

  clearAuth: () =>
    set({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isLoading: false,
    }),

  login: async (payload) => {
    set({ isLoading: true });
    try {
      const response = await loginApi(payload);
      syncPreferencesFromUser(response.user);
      set({
        user: response.user,
        accessToken: response.tokens.access,
        isAuthenticated: true,
        isLoading: false,
        isInitialized: true,
      });
      return response.user;
    } catch (error) {
      set({ isLoading: false });
      throw error;
    }
  },

  register: async (payload) => {
    set({ isLoading: true });
    try {
      const response = await registerApi(payload);
      syncPreferencesFromUser(response.user);
      set({
        user: response.user,
        accessToken: response.tokens.access,
        isAuthenticated: true,
        isLoading: false,
        isInitialized: true,
      });
      return response.user;
    } catch (error) {
      set({ isLoading: false });
      throw error;
    }
  },

  logout: async () => {
    set({ isLoading: true });
    try {
      if (get().isAuthenticated) {
        await logoutApi();
      }
    } catch {
      // Clear local session even if server token is already expired/blacklisted
    } finally {
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isLoading: false,
      });
    }
  },

  fetchCurrentUser: async () => {
    const user = await getCurrentUserApi();
    syncPreferencesFromUser(user);
    set({
      user,
      isAuthenticated: true,
    });
    return user;
  },

  initializeSession: async () => {
    if (get().isInitialized) return;
    set({ isLoading: true });
    try {
      const { access } = await refreshSessionApi();
      set({ accessToken: access, isAuthenticated: true });
      const user = await getCurrentUserApi();
      syncPreferencesFromUser(user);
      set({
        user,
        isAuthenticated: true,
        isLoading: false,
        isInitialized: true,
      });
    } catch {
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isLoading: false,
        isInitialized: true,
      });
    }
  },
}));

registerAuthBridge({
  getAccessToken: () => useAuthStore.getState().accessToken,
  setAccessToken: (token) => useAuthStore.getState().setAccessToken(token),
  onAuthFailure: () => useAuthStore.getState().clearAuth(),
});
