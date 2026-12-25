import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { I18nextProvider } from 'react-i18next';
import i18n from '../../../i18n';
import { apiClient, setCsrfToken } from '../../../shared/api/client';
import { useAuthStore } from '../../../store/useAuthStore';
import { VerifyEmailPendingPage } from '../pages/VerifyEmailPendingPage';
import { VerifyEmailPage } from '../pages/VerifyEmailPage';
import { ForgotPasswordPage } from '../pages/ForgotPasswordPage';
import { ResetPasswordPage } from '../pages/ResetPasswordPage';

function renderRoute(initialEntry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route
              path="/verify-email-pending"
              element={<VerifyEmailPendingPage />}
            />
            <Route path="/verify-email" element={<VerifyEmailPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route path="/login" element={<div>Login Page</div>} />
          </Routes>
        </MemoryRouter>
      </I18nextProvider>
    </QueryClientProvider>
  );
}

describe('Email Verification & Password Recovery Pages', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    setCsrfToken('csrf-test');
    await i18n.changeLanguage('en');
    useAuthStore.setState({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isInitialized: true,
      isLoading: false,
    });
  });

  it('resends verification email from pending page', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: { detail: 'Verification link sent.' },
    });

    renderRoute('/verify-email-pending?email=ali%40example.com');
    const user = userEvent.setup();
    await user.click(
      screen.getByRole('button', { name: /Resend verification email/i })
    );

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/auth/resend-verification/', {
        email: 'ali@example.com',
      });
      expect(screen.getByText('Verification link sent.')).toBeInTheDocument();
    });
  });

  it('verifies email token on VerifyEmailPage', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: { detail: 'Email verified successfully.' },
    });

    renderRoute('/verify-email?token=abc123');
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/auth/verify-email/', {
        token: 'abc123',
      });
      expect(
        screen.getByText('Email verified successfully.')
      ).toBeInTheDocument();
    });
  });

  it('submits forgot password request with generic success message', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: { detail: 'Reset link sent if account exists.' },
    });

    renderRoute('/forgot-password');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/Email/i), 'ali@example.com');
    await user.click(screen.getByRole('button', { name: /Send reset link/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/auth/password-reset/request/', {
        email: 'ali@example.com',
      });
      expect(
        screen.getByText('Reset link sent if account exists.')
      ).toBeInTheDocument();
    });
  });

  it('validates mismatch and resets password with valid token', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: { detail: 'Password has been reset.' },
    });

    renderRoute('/reset-password?token=reset-tok');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/^New password$/i), 'NewPass1234!');
    await user.type(screen.getByLabelText(/Confirm password/i), 'Different!');
    await user.click(screen.getByRole('button', { name: /Reset password/i }));

    expect(screen.getByText(/Passwords do not match/i)).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/Confirm password/i));
    await user.type(screen.getByLabelText(/Confirm password/i), 'NewPass1234!');
    await user.click(screen.getByRole('button', { name: /Reset password/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith('/auth/password-reset/confirm/', {
        token: 'reset-tok',
        new_password: 'NewPass1234!',
        new_password_confirm: 'NewPass1234!',
      });
      expect(screen.getByText('Password has been reset.')).toBeInTheDocument();
    });
  });
});
