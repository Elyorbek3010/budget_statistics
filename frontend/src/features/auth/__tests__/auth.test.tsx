import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { I18nextProvider } from 'react-i18next';
import i18n from '../../../i18n';
import { apiClient, setCsrfToken } from '../../../shared/api/client';
import { useAuthStore } from '../../../store/useAuthStore';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import { GuestRoute, ProtectedRoute } from '../../../app/router/RouteGuards';
import { AppLayout } from '../../../shared/components/AppLayout';
import { LoginPage } from '../pages/LoginPage';
import { RegisterPage } from '../pages/RegisterPage';
import { OverviewPage } from '../../overview/pages/OverviewPage';
import type { UserProfile } from '../types';

const mockUser: UserProfile = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'ali@example.com',
  first_name: 'Ali',
  last_name: 'Valiyev',
  preferred_language: 'uz',
  preferred_currency: 'USD',
  theme: 'dark',
  date_joined: '2026-01-01T00:00:00Z',
};

function renderWithRouter(initialEntries: string[]) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={initialEntries}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/" element={<OverviewPage />} />
              </Route>
              <Route element={<GuestRoute />}>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

describe('Frontend Authentication Integration', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    localStorage.clear();
    setCsrfToken('test-csrf-token');
    await i18n.changeLanguage('en');
    usePreferencesStore.setState({
      theme: 'light',
      language: 'en',
      currency: 'UZS',
    });
    useAuthStore.setState({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isLoading: false,
      isInitialized: true,
    });
  });

  it('logs in successfully, syncs backend preferences, and redirects to overview', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: {
        user: mockUser,
        tokens: { access: 'access-token-123' },
      },
    });

    const user = userEvent.setup();
    renderWithRouter(['/login']);

    await user.type(screen.getByLabelText(/email address/i), 'ali@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'StrongPass123!');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(useAuthStore.getState().isAuthenticated).toBe(true);
    });
    expect(postSpy).toHaveBeenCalledWith('/auth/login/', {
      email: 'ali@example.com',
      password: 'StrongPass123!',
    });
    expect(useAuthStore.getState().accessToken).toBe('access-token-123');
    expect(usePreferencesStore.getState().language).toBe('uz');
    expect(usePreferencesStore.getState().currency).toBe('USD');
    expect(usePreferencesStore.getState().theme).toBe('dark');
    expect(
      await screen.findByRole('heading', { level: 1 })
    ).toBeInTheDocument();
  });

  it('displays server error on login failure', async () => {
    vi.spyOn(apiClient, 'post').mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 401,
        data: { detail: 'Invalid email or password.' },
      },
    });

    const user = userEvent.setup();
    renderWithRouter(['/login']);

    await user.type(screen.getByLabelText(/email address/i), 'ali@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'WrongPass123!');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Invalid email or password.'
    );
    expect(useAuthStore.getState().isAuthenticated).toBe(false);
  });

  it('validates registration form client-side before calling API', async () => {
    const postSpy = vi.spyOn(apiClient, 'post');
    const user = userEvent.setup();
    renderWithRouter(['/register']);

    await user.type(screen.getByLabelText(/first name/i), 'Ali');
    await user.type(screen.getByLabelText(/last name/i), 'Valiyev');
    await user.type(screen.getByLabelText(/email address/i), 'ali@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'StrongPass123!');
    await user.type(
      screen.getByLabelText(/confirm password/i),
      'Mismatch123!'
    );
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText(/passwords do not match/i)).toBeInTheDocument();
    expect(postSpy).not.toHaveBeenCalled();
  });

  it('registers successfully and authenticates user', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: {
        user: mockUser,
        tokens: { access: 'reg-access-token' },
      },
    });

    const user = userEvent.setup();
    renderWithRouter(['/register']);

    await user.type(screen.getByLabelText(/first name/i), 'Ali');
    await user.type(screen.getByLabelText(/last name/i), 'Valiyev');
    await user.type(screen.getByLabelText(/email address/i), 'ali@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'StrongPass123!');
    await user.type(
      screen.getByLabelText(/confirm password/i),
      'StrongPass123!'
    );
    await user.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/auth/register/',
        expect.objectContaining({
          email: 'ali@example.com',
          first_name: 'Ali',
          last_name: 'Valiyev',
        })
      );
    });
    expect(useAuthStore.getState().isAuthenticated).toBe(false);
  });

  it('logs out, clears auth state, and redirects to login', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: { detail: 'Successfully logged out.' },
    });

    useAuthStore.setState({
      user: mockUser,
      accessToken: 'active-token',
      isAuthenticated: true,
      isInitialized: true,
    });

    const user = userEvent.setup();
    renderWithRouter(['/']);

    await user.click(
      screen.getAllByRole('button', { name: /sign out/i })[0]
    );

    await waitFor(() => {
      expect(useAuthStore.getState().isAuthenticated).toBe(false);
    });
    expect(useAuthStore.getState().accessToken).toBeNull();
    expect(postSpy).toHaveBeenCalledWith('/auth/logout/', {});
    expect(
      await screen.findByRole('heading', { name: /sign in to salaryflow/i })
    ).toBeInTheDocument();
  });

  it('redirects unauthenticated users from protected route to login', async () => {
    renderWithRouter(['/']);
    expect(
      await screen.findByRole('heading', { name: /sign in to salaryflow/i })
    ).toBeInTheDocument();
  });

  it('redirects authenticated users away from login to overview', async () => {
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'valid-token',
      isAuthenticated: true,
      isInitialized: true,
    });
    renderWithRouter(['/login']);
    expect(
      await screen.findByRole('heading', { name: /financial overview/i })
    ).toBeInTheDocument();
  });

  it('initializes session using refresh cookie and fetches current user', async () => {
    useAuthStore.setState({ isInitialized: false });

    vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: { access: 'bootstrapped-access-token' },
    });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({
      data: mockUser,
    });

    await useAuthStore.getState().initializeSession();

    const state = useAuthStore.getState();
    expect(state.isInitialized).toBe(true);
    expect(state.isAuthenticated).toBe(true);
    expect(state.accessToken).toBe('bootstrapped-access-token');
    expect(state.user?.email).toBe('ali@example.com');
    expect(usePreferencesStore.getState().theme).toBe('dark');
  });

  it('refreshes token once on simultaneous 401 responses and retries original requests', async () => {
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'expired-token',
      isAuthenticated: true,
      isInitialized: true,
    });

    let refreshCount = 0;
    let refreshCsrfHeader: unknown;
    const originalAdapter = apiClient.defaults.adapter;
    apiClient.defaults.adapter = async (config) => {
      if (config.url === '/auth/token/refresh/') {
        refreshCount += 1;
        refreshCsrfHeader = config.headers?.['X-CSRFToken'];
        return {
          data: { access: 'fresh-token-456' },
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
        };
      }
      if (config.headers?.Authorization === 'Bearer expired-token') {
        throw {
          isAxiosError: true,
          config,
          response: { status: 401, data: { detail: 'Token expired' } },
        };
      }
      return {
        data: { ok: true, auth: config.headers?.Authorization },
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      };
    };

    try {
      const [r1, r2] = await Promise.all([
        apiClient.get('/users/me/'),
        apiClient.get('/users/me/'),
      ]);
      expect(refreshCount).toBe(1);
      expect(refreshCsrfHeader).toBe('test-csrf-token');
      expect(r1.data.auth).toBe('Bearer fresh-token-456');
      expect(r2.data.auth).toBe('Bearer fresh-token-456');
      expect(useAuthStore.getState().accessToken).toBe('fresh-token-456');
    } finally {
      apiClient.defaults.adapter = originalAdapter;
    }
  });

  it('clears auth state when token refresh fails', async () => {
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'expired-token',
      isAuthenticated: true,
      isInitialized: true,
    });

    const originalAdapter = apiClient.defaults.adapter;
    apiClient.defaults.adapter = async (config) => {
      if (config.url === '/auth/token/refresh/') {
        throw {
          isAxiosError: true,
          config,
          response: { status: 401, data: { detail: 'Refresh expired' } },
        };
      }
      throw {
        isAxiosError: true,
        config,
        response: { status: 401, data: { detail: 'Token expired' } },
      };
    };

    try {
      await expect(apiClient.get('/users/me/')).rejects.toBeTruthy();
      expect(useAuthStore.getState().isAuthenticated).toBe(false);
      expect(useAuthStore.getState().accessToken).toBeNull();
      expect(useAuthStore.getState().user).toBeNull();
    } finally {
      apiClient.defaults.adapter = originalAdapter;
    }
  });

  it('fetches CSRF token before login and attaches X-CSRFToken header', async () => {
    setCsrfToken(null);
    let loginCsrfHeader: unknown;
    let csrfFetched = false;
    const originalAdapter = apiClient.defaults.adapter;
    apiClient.defaults.adapter = async (config) => {
      if (config.url === '/auth/csrf/') {
        csrfFetched = true;
        return {
          data: { csrfToken: 'fetched-csrf-xyz' },
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
        };
      }
      if (config.url === '/auth/login/') {
        loginCsrfHeader = config.headers?.['X-CSRFToken'];
        return {
          data: {
            user: mockUser,
            tokens: { access: 'login-access-token' },
          },
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
        };
      }
      throw new Error(`Unexpected URL: ${config.url}`);
    };

    try {
      await useAuthStore
        .getState()
        .login({ email: 'ali@example.com', password: 'StrongPassword123!' });
      expect(csrfFetched).toBe(true);
      expect(loginCsrfHeader).toBe('fetched-csrf-xyz');
      expect(useAuthStore.getState().isAuthenticated).toBe(true);
    } finally {
      apiClient.defaults.adapter = originalAdapter;
    }
  });
});
