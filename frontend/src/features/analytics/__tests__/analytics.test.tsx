import type { ReactNode } from 'react';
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
import { AnalyticsPage } from '../pages/AnalyticsPage';
import type { UserProfile } from '../../auth/types';

vi.mock('recharts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('recharts')>();
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: ReactNode }) => (
      <div style={{ width: 600, height: 300 }}>{children}</div>
    ),
  };
});

const mockUser: UserProfile = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'ali@example.com',
  first_name: 'Ali',
  last_name: 'Valiyev',
  preferred_language: 'en',
  preferred_currency: 'UZS',
  theme: 'light',
  date_joined: '2026-01-01T00:00:00Z',
};

const mockOverview = {
  currency: 'UZS',
  period_start: '2026-12-01T00:00:00Z',
  period_end: '2026-12-31T23:59:59Z',
  total_income: '5000000.0000',
  total_expenses: '1500000.0000',
  net_cash_flow: '3500000.0000',
  transaction_count: 5,
  income_transaction_count: 2,
  expense_transaction_count: 3,
  savings_rate: '70.00',
};

const mockComparison = {
  currency: 'UZS',
  current_period_start: '2026-12-01T00:00:00Z',
  current_period_end: '2026-12-31T23:59:59Z',
  previous_period_start: '2026-11-01T00:00:00Z',
  previous_period_end: '2026-11-30T23:59:59Z',
  current_income: '5000000.0000',
  previous_income: '4000000.0000',
  current_expenses: '1500000.0000',
  previous_expenses: '1000000.0000',
  income_percentage_change: '25.00',
  expense_percentage_change: '50.00',
  current_net_cash_flow: '3500000.0000',
  previous_net_cash_flow: '3000000.0000',
};

const mockTrends = {
  currency: 'UZS',
  interval: 'daily',
  period_start: '2026-12-01T00:00:00Z',
  period_end: '2026-12-02T23:59:59Z',
  points: [
    {
      period_label: '2026-12-01',
      date: '2026-12-01',
      income: '5000000.0000',
      expenses: '500000.0000',
      net_cash_flow: '4500000.0000',
    },
    {
      period_label: '2026-12-02',
      date: '2026-12-02',
      income: '0.0000',
      expenses: '1000000.0000',
      net_cash_flow: '-1000000.0000',
    },
  ],
};

const mockExpenseCategories = {
  currency: 'UZS',
  category_type: 'EXPENSE',
  period_start: '2026-12-01T00:00:00Z',
  period_end: '2026-12-31T23:59:59Z',
  total_amount: '1500000.0000',
  categories: [
    {
      category_id: 'cat-food',
      category_name: 'Food and groceries',
      system_key: 'expense_food',
      icon: 'utensils',
      color: '#F97316',
      total_amount: '1500000.0000',
      transaction_count: 3,
      percentage: '100.00',
    },
  ],
};

const mockIncomeCategories = {
  currency: 'UZS',
  category_type: 'INCOME',
  period_start: '2026-12-01T00:00:00Z',
  period_end: '2026-12-31T23:59:59Z',
  total_amount: '5000000.0000',
  categories: [
    {
      category_id: 'cat-salary',
      category_name: 'Salary',
      system_key: 'income_salary',
      icon: 'banknote',
      color: '#16A34A',
      total_amount: '5000000.0000',
      transaction_count: 2,
      percentage: '100.00',
    },
  ],
};

function renderAnalytics() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/analytics']}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/analytics" element={<AnalyticsPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

describe('Analytics Page Integration', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    setCsrfToken('csrf-test');
    await i18n.changeLanguage('en');
    usePreferencesStore.setState({
      theme: 'light',
      language: 'en',
      currency: 'UZS',
    });
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'test-token',
      isAuthenticated: true,
      isLoading: false,
      isInitialized: true,
    });
  });

  it('renders summary cards, comparison indicators, and category breakdowns', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url, config) => {
      if (url === '/analytics/overview/') return { data: mockOverview };
      if (url === '/analytics/comparison/') return { data: mockComparison };
      if (url === '/analytics/trends/') return { data: mockTrends };
      if (url === '/analytics/categories/') {
        const params = config?.params as Record<string, string> | undefined;
        return params?.category_type === 'INCOME'
          ? { data: mockIncomeCategories }
          : { data: mockExpenseCategories };
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAnalytics();

    expect(
      await screen.findByText('3,500,000 UZS')
    ).toBeInTheDocument();
    expect(screen.getByText('70.00%')).toBeInTheDocument();
    expect(screen.getByText(/\+25\.00% vs previous/i)).toBeInTheDocument();
    expect(screen.getByText('Food and groceries')).toBeInTheDocument();
    expect(screen.getByText('Salary')).toBeInTheDocument();
  });

  it('updates API queries when currency and period filters change', async () => {
    const getSpy = vi
      .spyOn(apiClient, 'get')
      .mockImplementation(async (url, config) => {
        if (url === '/analytics/overview/') return { data: mockOverview };
        if (url === '/analytics/comparison/') return { data: mockComparison };
        if (url === '/analytics/trends/') return { data: mockTrends };
        if (url === '/analytics/categories/') {
          const params = config?.params as Record<string, string> | undefined;
          return params?.category_type === 'INCOME'
            ? { data: mockIncomeCategories }
            : { data: mockExpenseCategories };
        }
        throw new Error(`Unexpected GET ${url}`);
      });

    const user = userEvent.setup();
    renderAnalytics();

    await screen.findByText('3,500,000 UZS');

    await user.selectOptions(screen.getByLabelText(/^currency$/i), 'USD');
    await user.selectOptions(screen.getByLabelText(/^period$/i), 'yearly');

    await waitFor(() => {
      expect(getSpy).toHaveBeenCalledWith(
        '/analytics/overview/',
        expect.objectContaining({
          params: expect.objectContaining({
            currency: 'USD',
            period: 'yearly',
          }),
        })
      );
    });
  });

  it('renders empty and error states safely', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url, config) => {
      if (url === '/analytics/overview/') {
        return {
          data: {
            ...mockOverview,
            total_income: '0.0000',
            total_expenses: '0.0000',
            net_cash_flow: '0.0000',
            savings_rate: '0.00',
          },
        };
      }
      if (url === '/analytics/comparison/') return { data: mockComparison };
      if (url === '/analytics/trends/') {
        return { data: { ...mockTrends, points: [] } };
      }
      if (url === '/analytics/categories/') {
        const params = config?.params as Record<string, string> | undefined;
        return {
          data: {
            ...mockExpenseCategories,
            category_type: params?.category_type ?? 'EXPENSE',
            categories: [],
          },
        };
      }
      throw new Error(`Unexpected GET ${url}`);
    });

    renderAnalytics();
    expect(
      await screen.findByText(/No expenses recorded in this period/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No income recorded in this period/i)
    ).toBeInTheDocument();
  });

  it('renders error alert when analytics API fails and supports language/theme toggles', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('Server down'));
    vi.spyOn(apiClient, 'patch').mockResolvedValue({ data: mockUser });

    const user = userEvent.setup();
    renderAnalytics();

    expect(
      await screen.findByText(/Unable to load analytics data/i)
    ).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/language/i), 'uz');
    expect(
      await screen.findByRole('heading', { name: /Moliyaviy tahlillar/i })
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /toggle theme|mavzuni/i }));
    expect(usePreferencesStore.getState().theme).toBe('dark');
  });
});
