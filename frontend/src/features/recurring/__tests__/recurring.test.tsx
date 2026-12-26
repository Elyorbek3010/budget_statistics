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
import { ProtectedRoute } from '../../../app/router/RouteGuards';
import { AppLayout } from '../../../shared/components/AppLayout';
import { RecurringPage } from '../pages/RecurringPage';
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

const mockWallet = {
  id: 'w-1',
  name: 'Main Wallet',
  currencies: [
    {
      id: 'wc-usd',
      currency: 'USD',
      opening_balance: '0.0000',
      current_balance: '1000.0000',
      opening_balance_editable: true,
      is_active: true,
    },
  ],
};

const mockCategories = [
  {
    id: 'cat-rent',
    name: 'Housing and rent',
    system_key: 'expense_housing_rent',
    category_type: 'EXPENSE',
    icon: 'home',
    color: '#ef4444',
    is_system: true,
    is_active: true,
  },
];

const mockRule = {
  id: 'rule-1',
  wallet_currency: 'wc-usd',
  currency: 'USD',
  category: 'cat-rent',
  category_name: 'Housing and rent',
  category_system_key: 'expense_housing_rent',
  category_icon: 'home',
  category_color: '#ef4444',
  transaction_type: 'EXPENSE',
  income_classification: null,
  amount: '500.0000',
  description: 'Apartment rent',
  frequency: 'MONTHLY',
  interval: 1,
  weekday: null,
  day_of_month: 1,
  start_date: '2026-01-01',
  start_time: '09:00:00',
  timezone_name: 'UTC',
  end_date: null,
  next_run_at: '2026-02-01T09:00:00Z',
  last_run_at: '2026-01-01T09:00:00Z',
  status: 'ACTIVE',
  last_error_code: '',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

function renderRecurring() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/recurring']}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/recurring" element={<RecurringPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </I18nextProvider>
    </QueryClientProvider>
  );
}

describe('RecurringPage', () => {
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

const mockSummary = {
  month: '2026-12',
  currency: 'USD',
  monthly_salary: '3000.0000',
  planned_expenses: '1000.0000',
  actual_expenses: '500.0000',
  remaining_planned_allocation: '500.0000',
  savings_allocation: '400.0000',
  actual_wallet_balance: '2500.0000',
  top_spending_categories: [
    {
      category_id: 'cat-rent',
      category_name: 'Housing and rent',
      category_system_key: 'expense_housing_rent',
      category_icon: 'home',
      category_color: '#ef4444',
      total_amount: '500.0000',
      percentage: '100.00',
    },
  ],
};

  it('renders monthly plan summary, saved templates, and loads execution history', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/categories/') return { data: mockCategories };
      if (url === '/recurring/') return { data: [mockRule] };
      if (url === '/recurring/monthly-summary/') return { data: mockSummary };
      if (url === '/recurring/rule-1/executions/') {
        return {
          data: [
            {
              id: 'exec-1',
              recurring_rule: 'rule-1',
              scheduled_for: '2026-01-01T09:00:00Z',
              transaction: 'tx-1',
              status: 'SUCCESS',
              error_code: '',
              executed_at: '2026-01-01T09:00:02Z',
              created_at: '2026-01-01T09:00:02Z',
            },
          ],
        };
      }
      return { data: {} };
    });

    renderRecurring();

    await waitFor(() => {
      expect(screen.getByText(/Apartment rent/i)).toBeInTheDocument();
      expect(screen.getByText(/Monthly Plan vs Actual/i)).toBeInTheDocument();
      expect(screen.getByText(/Highest-Spending Categories/i)).toBeInTheDocument();
    });

    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /History/i }));

    await waitFor(() => {
      expect(screen.getByText('SUCCESS')).toBeInTheDocument();
    });
  });

  it('creates a new template, manually confirms it, and pauses it', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/categories/') return { data: mockCategories };
      if (url === '/recurring/') return { data: [mockRule] };
      if (url === '/recurring/monthly-summary/') return { data: mockSummary };
      return { data: [] };
    });

    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockImplementation(async (url) => {
        if (url === '/recurring/') return { data: mockRule };
        if (url === '/recurring/rule-1/confirm/') return { data: { id: 'tx-1' } };
        if (url === '/recurring/rule-1/pause/') {
          return { data: { ...mockRule, status: 'PAUSED' } };
        }
        return { data: {} };
      });

    renderRecurring();

    await waitFor(() => {
      expect(screen.getByText(/Apartment rent/i)).toBeInTheDocument();
    });

    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/^Amount$/i), '500');
    await user.click(screen.getByRole('button', { name: /Create Rule/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/recurring/',
        expect.objectContaining({
          amount: '500',
          transaction_type: 'EXPENSE',
        })
      );
    });

    await user.click(screen.getByRole('button', { name: /Use & Confirm/i }));
    const confirmButtons = screen.getAllByRole('button', {
      name: /Use & Confirm/i,
    });
    await user.click(confirmButtons[0]);

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/recurring/rule-1/confirm/',
        expect.objectContaining({
          amount: '500.0000',
        })
      );
    });

    await user.click(screen.getByRole('button', { name: /^Pause$/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/recurring/rule-1/pause/');
    });
  });
});
