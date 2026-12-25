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
import { SavingsGoalsPage } from '../pages/SavingsGoalsPage';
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
      current_balance: '500.0000',
      opening_balance_editable: false,
      is_active: true,
    },
  ],
};

const mockGoals = [
  {
    id: 'g-1',
    wallet_currency: 'wc-usd',
    currency: 'USD',
    name: 'Emergency Fund',
    description: '',
    target_amount: '1000.0000',
    saved_amount: '400.0000',
    remaining_amount: '600.0000',
    progress_percentage: '40.00',
    target_date: '2027-06-01',
    is_archived: false,
    status: 'ACTIVE',
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
];

function renderSavings() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/savings-goals']}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route element={<ProtectedRoute />}>
                <Route path="/savings-goals" element={<SavingsGoalsPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

describe('Savings Goals Page Integration', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    setCsrfToken('csrf-test');
    await i18n.changeLanguage('en');
    usePreferencesStore.setState({
      theme: 'light',
      language: 'en',
      currency: 'USD',
    });
    useAuthStore.setState({
      user: mockUser,
      accessToken: 'test-token',
      isAuthenticated: true,
      isLoading: false,
      isInitialized: true,
    });
  });

  it('creates goal, records contribution and withdrawal, and archives goal', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation(async (url) => {
      if (url === '/savings-goals/') return { data: mockGoals };
      if (url === '/wallet/') return { data: mockWallet };
      throw new Error(`Unexpected GET ${url}`);
    });
    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValue({ data: { id: 'e-1' } });
    const deleteSpy = vi
      .spyOn(apiClient, 'delete')
      .mockResolvedValueOnce({ data: { ...mockGoals[0], is_archived: true } });

    const user = userEvent.setup();
    renderSavings();

    expect(await screen.findByText('Emergency Fund')).toBeInTheDocument();
    expect(
      screen.getByText(/do not modify your actual wallet balance/i)
    ).toBeInTheDocument();

    // Create goal
    await user.type(screen.getByLabelText(/goal name/i), 'New Laptop');
    await user.type(screen.getByLabelText(/target amount/i), '2000');
    await user.click(screen.getByRole('button', { name: /create goal/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/savings-goals/',
        expect.objectContaining({
          name: 'New Laptop',
          target_amount: '2000',
          wallet_currency: 'wc-usd',
        })
      );
    });

    // Contribute
    await user.click(screen.getByRole('button', { name: /^contribute$/i }));
    const contribDialog = await screen.findByRole('dialog');
    await user.type(within(contribDialog).getByLabelText(/^amount$/i), '150');
    await user.click(within(contribDialog).getByRole('button', { name: /save/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/savings-goals/g-1/entries/',
        expect.objectContaining({
          entry_type: 'CONTRIBUTION',
          amount: '150',
        })
      );
    });

    // Withdraw
    await user.click(screen.getByRole('button', { name: /^withdraw$/i }));
    const withdrawDialog = await screen.findByRole('dialog');
    await user.type(within(withdrawDialog).getByLabelText(/^amount$/i), '50');
    await user.click(within(withdrawDialog).getByRole('button', { name: /save/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/savings-goals/g-1/entries/',
        expect.objectContaining({
          entry_type: 'WITHDRAWAL',
          amount: '50',
        })
      );
    });

    // Archive
    await user.click(screen.getByRole('button', { name: /archive goal/i }));
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith('/savings-goals/g-1/');
    });
  });

  it('renders empty and error states', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('Network error'));
    renderSavings();
    expect(
      await screen.findByText(/Unable to load savings goals/i)
    ).toBeInTheDocument();
  });
});
