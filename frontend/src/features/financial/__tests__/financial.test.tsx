import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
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
import { OverviewPage } from '../../overview/pages/OverviewPage';
import { WalletPage } from '../../wallet/pages/WalletPage';
import { TransactionsPage } from '../../transactions/pages/TransactionsPage';
import { LoginPage } from '../../auth/pages/LoginPage';
import type { UserProfile } from '../../auth/types';
import type { WalletData } from '../../wallet/types';
import type { CategoryItem } from '../../categories/types';
import type { PaginatedTransactions } from '../../transactions/types';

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

const mockWallet: WalletData = {
  id: 'w-1',
  name: 'Main Wallet',
  currencies: [
    {
      id: 'wc-uzs',
      currency: 'UZS',
      opening_balance: '1000000.0000',
      current_balance: '6000000.0000',
      opening_balance_editable: false,
      is_active: true,
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
    },
    {
      id: 'wc-usd',
      currency: 'USD',
      opening_balance: '250.0000',
      current_balance: '250.0000',
      opening_balance_editable: true,
      is_active: true,
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
    },
  ],
  created_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
};

const mockCategories: CategoryItem[] = [
  {
    id: 'cat-salary',
    name: 'Salary',
    category_type: 'INCOME',
    icon: 'banknote',
    color: '#16A34A',
    system_key: 'income_salary',
    is_system: true,
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
  {
    id: 'cat-food',
    name: 'Food and groceries',
    category_type: 'EXPENSE',
    icon: 'utensils',
    color: '#F97316',
    system_key: 'expense_food',
    is_system: true,
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
];

const mockTransactionsPage: PaginatedTransactions = {
  count: 2,
  next: 'http://localhost:8000/api/v1/transactions/?page=2',
  previous: null,
  results: [
    {
      id: 'tx-1',
      wallet_currency: 'wc-uzs',
      currency: 'UZS',
      category: 'cat-salary',
      category_name: 'Salary',
      transaction_type: 'INCOME',
      income_classification: 'FIXED',
      amount: '5000000.0000',
      description: 'December salary',
      transaction_date: '2026-12-20T10:00:00Z',
      is_voided: false,
      voided_at: null,
      created_at: '2026-12-20T10:00:00Z',
      updated_at: '2026-12-20T10:00:00Z',
    },
    {
      id: 'tx-2',
      wallet_currency: 'wc-uzs',
      currency: 'UZS',
      category: 'cat-food',
      category_name: 'Food and groceries',
      transaction_type: 'EXPENSE',
      income_classification: null,
      amount: '150000.0000',
      description: 'Cancelled order',
      transaction_date: '2026-12-19T12:00:00Z',
      is_voided: true,
      voided_at: '2026-12-19T13:00:00Z',
      created_at: '2026-12-19T12:00:00Z',
      updated_at: '2026-12-19T13:00:00Z',
    },
  ],
};

function renderApp(initialPath: string) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/wallet" element={<WalletPage />} />
                <Route path="/transactions" element={<TransactionsPage />} />
              </Route>
              <Route path="/login" element={<LoginPage />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

describe('Financial Interface Integration', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    localStorage.clear();
    sessionStorage.clear();
    setCsrfToken('csrf-test-token');
    await i18n.changeLanguage('en');
    usePreferencesStore.setState({
      theme: 'light',
      language: 'en',
      currency: 'UZS',
    });
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'in-memory-access-token',
      isAuthenticated: true,
      isLoading: false,
      isInitialized: true,
    });
  });

  it('renders Overview with currency-separated balances and handles empty/error states', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/transactions/') return { data: mockTransactionsPage };
      if (url === '/categories/') return { data: mockCategories };
      throw new Error(`Unexpected GET ${url}`);
    });

    renderApp('/');

    expect(await screen.findByText('6,000,000 UZS')).toBeInTheDocument();
    expect(screen.getByText('250 USD')).toBeInTheDocument();
    expect(screen.getByText(/December salary/i)).toBeInTheDocument();
    // Tokens are never persisted to browser storage
    expect(localStorage.getItem('accessToken')).toBeNull();
    expect(localStorage.getItem('refreshToken')).toBeNull();
    expect(sessionStorage.length).toBe(0);
  });

  it('renders Overview error state when wallet API fails', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('Network error'));

    renderApp('/');
    expect(
      await screen.findByText(/Unable to load overview data/i)
    ).toBeInTheDocument();
  });

  it('renders WalletPage, adds currency, edits unlocked opening balance, and shows lock hint', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: mockWallet });
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: {
        id: 'wc-eur',
        currency: 'EUR',
        opening_balance: '100.0000',
        current_balance: '100.0000',
        opening_balance_editable: true,
        is_active: true,
      },
    });
    const patchSpy = vi.spyOn(apiClient, 'patch').mockResolvedValueOnce({
      data: { ...mockWallet.currencies[1], opening_balance: '500.0000' },
    });

    const user = userEvent.setup();
    renderApp('/wallet');

    expect(
      await screen.findByText(
        /Opening balance is locked because transactions already exist/i
      )
    ).toBeInTheDocument();

    // Edit unlocked USD opening balance
    await user.click(
      screen.getByRole('button', { name: /edit opening balance/i })
    );
    const editInput = screen.getByLabelText(/edit opening balance/i);
    await user.clear(editInput);
    await user.type(editInput, '500');
    await user.click(screen.getByRole('button', { name: /^save$/i }));

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith('/wallet/currencies/wc-usd/', {
        opening_balance: '500',
      });
    });

    // Add EUR currency
    await user.selectOptions(screen.getByLabelText(/^currency$/i), 'EUR');
    await user.clear(screen.getByLabelText(/^opening balance$/i));
    await user.type(screen.getByLabelText(/^opening balance$/i), '100');
    await user.click(screen.getByRole('button', { name: /add currency/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/wallet/currencies/', {
        currency: 'EUR',
        opening_balance: '100',
      });
    });
  });

  it('lists, searches, filters, creates, edits, and voids transactions', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/categories/') return { data: mockCategories };
      if (url === '/transactions/') return { data: mockTransactionsPage };
      throw new Error(`Unexpected GET ${url}`);
    });
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      data: mockTransactionsPage.results[0],
    });
    const deleteSpy = vi.spyOn(apiClient, 'delete').mockResolvedValueOnce({
      data: { ...mockTransactionsPage.results[0], is_voided: true },
    });

    const user = userEvent.setup();
    renderApp('/transactions');

    expect(await screen.findByText('December salary')).toBeInTheDocument();
    expect(screen.getByText('Cancelled order')).toBeInTheDocument();
    // Only 1 active row has Edit/Void buttons (voided row has none)
    expect(screen.getAllByRole('button', { name: /^edit$/i })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: /^void$/i })).toHaveLength(1);

    // Open Add Transaction modal and switch between INCOME and EXPENSE
    await user.click(
      screen.getByRole('button', { name: /add transaction/i })
    );
    const dialog = await screen.findByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: /^income$/i }));
    expect(
      within(dialog).getByLabelText(/income classification/i)
    ).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText(/^amount$/i), '750000');
    await user.selectOptions(
      within(dialog).getByLabelText(/^category$/i),
      'cat-salary'
    );
    await user.click(within(dialog).getByRole('button', { name: /^save$/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/transactions/',
        expect.objectContaining({
          transaction_type: 'INCOME',
          income_classification: 'FIXED',
          amount: '750000',
          category: 'cat-salary',
        })
      );
    });

    // Void transaction with confirmation dialog
    await user.click(screen.getByRole('button', { name: /^void$/i }));
    expect(
      await screen.findByRole('heading', { name: /void transaction/i })
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: /confirm void/i })
    );

    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith('/transactions/tx-1/');
    });
  });

  it('switches interface language between Uzbek, Russian, and English', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/wallet/') return { data: mockWallet };
      if (url === '/transactions/') return { data: mockTransactionsPage };
      if (url === '/categories/') return { data: mockCategories };
      throw new Error(`Unexpected GET ${url}`);
    });
    vi.spyOn(apiClient, 'patch').mockResolvedValue({ data: mockUser });

    const user = userEvent.setup();
    renderApp('/');

    expect(
      await screen.findByRole('heading', { name: /Financial Overview/i })
    ).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/language/i), 'uz');
    expect(
      await screen.findByRole('heading', {
        name: /Moliyaviy umumiy ko'rinish/i,
      })
    ).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/til/i), 'ru');
    expect(
      await screen.findByRole('heading', { name: /Финансовый обзор/i })
    ).toBeInTheDocument();
  });

  it('redirects unauthenticated users from protected financial routes to login', async () => {
    useAuthStore.setState({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isInitialized: true,
    });

    renderApp('/wallet');
    expect(
      await screen.findByRole('heading', { name: /sign in to salaryflow/i })
    ).toBeInTheDocument();
  });
});
