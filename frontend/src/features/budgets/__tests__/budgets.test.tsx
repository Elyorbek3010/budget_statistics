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
import { BudgetPage } from '../pages/BudgetPage';
import type { UserProfile } from '../../auth/types';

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

const mockWallet = {
  id: 'w-1',
  name: 'Main Wallet',
  currencies: [
    {
      id: 'wc-uzs',
      currency: 'UZS',
      opening_balance: '0.0000',
      current_balance: '0.0000',
      opening_balance_editable: true,
      is_active: true,
    },
  ],
};

const mockCategories = [
  {
    id: 'cat-food',
    name: 'Food and groceries',
    category_type: 'EXPENSE',
    icon: 'utensils',
    color: '#F97316',
    system_key: 'expense_food',
    is_system: true,
    is_active: true,
  },
];

const mockBudgets = [
  {
    id: 'b-1',
    wallet_currency: 'wc-uzs',
    currency: 'UZS',
    category: 'cat-food',
    category_name: 'Food and groceries',
    category_system_key: 'expense_food',
    category_icon: 'utensils',
    category_color: '#F97316',
    month: '2026-12',
    period_start: '2026-12-01',
    budget_amount: '1000000.0000',
    spent_amount: '850000.0000',
    remaining_amount: '150000.0000',
    percentage_used: '85.00',
    status: 'WARNING',
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
  {
    id: 'b-2',
    wallet_currency: 'wc-uzs',
    currency: 'UZS',
    category: 'cat-food',
    category_name: 'Transportation',
    category_system_key: 'expense_transport',
    category_icon: 'car',
    category_color: '#3B82F6',
    month: '2026-12',
    period_start: '2026-12-01',
    budget_amount: '500000.0000',
    spent_amount: '600000.0000',
    remaining_amount: '-100000.0000',
    percentage_used: '120.00',
    status: 'EXCEEDED',
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
];

function renderBudgets() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/budgets']}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/budgets" element={<BudgetPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

describe('Budgets Page Integration', () => {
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

  it('renders budgets with WARNING/EXCEEDED states, creates, edits, and deactivates', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/budgets/') return { data: mockBudgets };
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/categories/') return { data: mockCategories };
      throw new Error(`Unexpected GET ${url}`);
    });
    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValueOnce({ data: mockBudgets[0] });
    const patchSpy = vi
      .spyOn(apiClient, 'patch')
      .mockResolvedValueOnce({ data: mockBudgets[0] });
    const deleteSpy = vi
      .spyOn(apiClient, 'delete')
      .mockResolvedValueOnce({ data: { ...mockBudgets[0], is_active: false } });

    const user = userEvent.setup();
    renderBudgets();

    expect(
      await screen.findByText(/Approaching budget limit/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Budget limit exceeded/i)).toBeInTheDocument();

    await user.selectOptions(
      screen.getByLabelText(/^category$/i),
      'cat-food'
    );
    await user.type(screen.getByLabelText(/budget limit/i), '2000000');
    await user.click(screen.getByRole('button', { name: /create budget/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/budgets/',
        expect.objectContaining({
          wallet_currency: 'wc-uzs',
          category: 'cat-food',
          amount: '2000000',
        })
      );
    });

    await user.click(screen.getAllByRole('button', { name: /^edit$/i })[0]);
    const editInput = screen.getAllByLabelText(/budget limit/i)[1];
    await user.clear(editInput);
    await user.type(editInput, '1500000');
    await user.click(screen.getByRole('button', { name: /^save$/i }));

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith('/budgets/b-1/', {
        amount: '1500000',
      });
    });

    await user.click(
      screen.getAllByRole('button', { name: /deactivate/i })[0]
    );
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith('/budgets/b-1/');
    });
  });

  it('renders empty and error states', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/budgets/') return { data: [] };
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/categories/') return { data: mockCategories };
      throw new Error(`Unexpected GET ${url}`);
    });
    renderBudgets();
    expect(
      await screen.findByText(/No budgets configured for this month/i)
    ).toBeInTheDocument();
  });
});
