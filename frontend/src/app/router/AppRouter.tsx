import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from '../../shared/components/AppLayout';
import { OverviewPage } from '../../features/overview/pages/OverviewPage';
import { WalletPage } from '../../features/wallet/pages/WalletPage';
import { TransactionsPage } from '../../features/transactions/pages/TransactionsPage';
import { CategoriesPage } from '../../features/categories/pages/CategoriesPage';
import { AnalyticsPage } from '../../features/analytics/pages/AnalyticsPage';
import { BudgetPage } from '../../features/budgets/pages/BudgetPage';
import { SavingsGoalsPage } from '../../features/savings/pages/SavingsGoalsPage';
import { SavingsGoalDetailPage } from '../../features/savings/pages/SavingsGoalDetailPage';
import { RecurringPage } from '../../features/recurring/pages/RecurringPage';
import { NotificationPage } from '../../features/notifications/pages/NotificationPage';
import { SettingsPage } from '../../features/settings/pages/SettingsPage';
import { LoginPage } from '../../features/auth/pages/LoginPage';
import { RegisterPage } from '../../features/auth/pages/RegisterPage';
import { VerifyEmailPendingPage } from '../../features/auth/pages/VerifyEmailPendingPage';
import { VerifyEmailPage } from '../../features/auth/pages/VerifyEmailPage';
import { ForgotPasswordPage } from '../../features/auth/pages/ForgotPasswordPage';
import { ResetPasswordPage } from '../../features/auth/pages/ResetPasswordPage';
import { VerifyEmailChangePage } from '../../features/auth/pages/VerifyEmailChangePage';
import { GuestRoute, ProtectedRoute } from './RouteGuards';

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route element={<ProtectedRoute />}>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/wallet" element={<WalletPage />} />
            <Route path="/transactions" element={<TransactionsPage />} />
            <Route path="/categories" element={<CategoriesPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/budgets" element={<BudgetPage />} />
            <Route path="/savings-goals" element={<SavingsGoalsPage />} />
            <Route
              path="/savings-goals/:goalId"
              element={<SavingsGoalDetailPage />}
            />
            <Route path="/recurring" element={<RecurringPage />} />
            <Route path="/notifications" element={<NotificationPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>

          <Route element={<GuestRoute />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/verify-email-pending"
              element={<VerifyEmailPendingPage />}
            />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
          </Route>

          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route
            path="/verify-email-change"
            element={<VerifyEmailChangePage />}
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
