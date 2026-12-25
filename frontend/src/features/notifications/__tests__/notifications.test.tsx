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
import { AppLayout } from '../../../shared/components/AppLayout';
import { ProtectedRoute } from '../../../app/router/RouteGuards';
import { NotificationPage } from '../pages/NotificationPage';
import { isSafeInternalRoute } from '../utils/notificationHelpers';
import type { UserProfile } from '../../auth/types';

const mockUser: UserProfile = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'ali@example.com',
  first_name: 'Ali',
  last_name: 'Valiyev',
  preferred_language: 'en',
  preferred_currency: 'USD',
  theme: 'light',
  date_joined: '2026-01-01T00:00:00Z',
};

const mockNotifications = [
  {
    id: 'n-1',
    notification_type: 'BUDGET_WARNING',
    title_key: 'notifications.events.budgetWarning.title',
    message_key: 'notifications.events.budgetWarning.message',
    payload: {
      category_name: 'Food',
      category_system_key: '',
      currency: 'USD',
      budget_percentage: '85.00',
      spent_amount: '85.0000',
      budget_amount: '100.0000',
    },
    action_url: '/budgets',
    is_read: false,
    read_at: null,
    is_dismissed: false,
    dismissed_at: null,
    created_at: '2026-05-01T10:00:00Z',
  },
];

function renderApp(initialPath = '/notifications') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/notifications" element={<NotificationPage />} />
                <Route path="/budgets" element={<div>Budgets Target</div>} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </I18nextProvider>
    </QueryClientProvider>
  );
}

describe('Notification Center', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    setCsrfToken('csrf-test');
    await i18n.changeLanguage('en');
    usePreferencesStore.setState({
      language: 'en',
      currency: 'USD',
      theme: 'light',
    });
    useAuthStore.setState({
      user: mockUser,
      isAuthenticated: true,
      isInitialized: true,
      isLoading: false,
    });
  });

  it('validates safe internal routes', () => {
    expect(isSafeInternalRoute('/budgets')).toBe(true);
    expect(isSafeInternalRoute('/savings-goals/123')).toBe(true);
    expect(isSafeInternalRoute('https://evil.example.com')).toBe(false);
    expect(isSafeInternalRoute('//evil.example.com')).toBe(false);
    expect(isSafeInternalRoute('javascript:alert(1)')).toBe(false);
  });

  it('displays unread badge, opens dropdown, marks read and dismisses', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/notifications/unread-count/') {
        return { data: { unread_count: 1 } };
      }
      if (url === '/notifications/') {
        return {
          data: {
            count: 1,
            next: null,
            previous: null,
            results: mockNotifications,
          },
        };
      }
      return { data: {} };
    });

    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValue({ data: { ...mockNotifications[0], is_read: true } });

    renderApp('/notifications');

    await waitFor(() => {
      expect(
        screen.getByTestId('notification-unread-badge')
      ).toHaveTextContent('1');
    });

    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Open notifications/i }));

    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: /Notifications/i })).toBeInTheDocument();
    });

    await user.click(screen.getAllByRole('button', { name: /Mark as read/i })[0]);
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/notifications/n-1/read/');
    });

    await user.click(screen.getAllByRole('button', { name: /Dismiss/i })[0]);
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/notifications/n-1/dismiss/');
    });
  });

  it('renders empty state and handles mark all read', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/notifications/unread-count/') {
        return { data: { unread_count: 0 } };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });
    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValue({ data: { updated_count: 0 } });

    renderApp('/notifications');

    await waitFor(() => {
      expect(
        screen.getByText(/You're all caught up/i)
      ).toBeInTheDocument();
    });

    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Mark all as read/i }));
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/notifications/read-all/');
    });
  });
});
