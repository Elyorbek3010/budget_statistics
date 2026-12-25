import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { AlertTriangle, Ban, Pencil, Plus } from 'lucide-react';
import type { SupportedCurrency } from '../../../shared/types/common';
import {
  formatMoney,
  isValidPositiveDecimal,
} from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import { parseApiError } from '../../auth/api/authApi';
import { useCategoriesQuery } from '../../categories/api/categoryApi';
import {
  CategoryIcon,
  getCategoryDisplayName,
} from '../../categories/utils/categoryHelpers';
import { useWalletQuery } from '../../wallet/api/walletApi';
import {
  useBudgetsQuery,
  useCreateBudgetMutation,
  useDeactivateBudgetMutation,
  useUpdateBudgetMutation,
} from '../api/budgetApi';

function getCurrentMonthString(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

export function BudgetPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const [month, setMonth] = useState(getCurrentMonthString);
  const [currencyFilter, setCurrencyFilter] = useState<SupportedCurrency | ''>(
    ''
  );
  const [walletCurrencyId, setWalletCurrencyId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [amount, setAmount] = useState('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingAmount, setEditingAmount] = useState('');
  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const budgetsQuery = useBudgetsQuery({
    month,
    currency: currencyFilter || undefined,
    is_active: true,
  });
  const walletQuery = useWalletQuery();
  const categoriesQuery = useCategoriesQuery({
    category_type: 'EXPENSE',
    is_active: true,
  });

  const createMutation = useCreateBudgetMutation();
  const updateMutation = useUpdateBudgetMutation();
  const deactivateMutation = useDeactivateBudgetMutation();

  const currencies = walletQuery.data?.currencies ?? [];
  const selectedWcId = walletCurrencyId || currencies[0]?.id || '';
  const expenseCategories = categoriesQuery.data ?? [];

  const handleCreate = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!selectedWcId || !categoryId) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.categoryRequired'),
      });
      return;
    }
    if (!isValidPositiveDecimal(amount)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await createMutation.mutateAsync({
        wallet_currency: selectedWcId,
        category: categoryId,
        amount: amount.trim(),
        month,
      });
      setAmount('');
      setCategoryId('');
      setFeedback({ type: 'success', text: t('budgets.createdSuccess') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleSaveEdit = async (budgetId: string) => {
    setFeedback(null);
    if (!isValidPositiveDecimal(editingAmount)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await updateMutation.mutateAsync({
        budgetId,
        payload: { amount: editingAmount.trim() },
      });
      setEditingId(null);
      setFeedback({ type: 'success', text: t('budgets.updatedSuccess') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleDeactivate = async (budgetId: string) => {
    setFeedback(null);
    try {
      await deactivateMutation.mutateAsync(budgetId);
      setFeedback({ type: 'success', text: t('budgets.deactivatedSuccess') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('budgets.title')}</h1>
        <p className="muted page-subtitle">{t('budgets.subtitle')}</p>
      </div>

      {feedback && (
        <div
          className={
            feedback.type === 'success' ? 'alert-success' : 'alert-error'
          }
          role="alert"
        >
          {feedback.text}
        </div>
      )}

      {/* Filters */}
      <section className="card">
        <div className="filters-grid">
          <div className="form-group">
            <label htmlFor="budget-month">{t('budgets.month')}</label>
            <input
              id="budget-month"
              type="month"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="budget-currency-filter">
              {t('transactions.currency')}
            </label>
            <select
              id="budget-currency-filter"
              value={currencyFilter}
              onChange={(e) =>
                setCurrencyFilter(e.target.value as SupportedCurrency | '')
              }
              className="form-input"
            >
              <option value="">{t('transactions.allCurrencies')}</option>
              <option value="UZS">UZS</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="RUB">RUB</option>
            </select>
          </div>
        </div>
      </section>

      {/* Create Budget */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('budgets.createTitle')}</h2>
        <form onSubmit={handleCreate} className="inline-form">
          <div className="form-group">
            <label htmlFor="budget-wc">{t('transactions.currency')}</label>
            <select
              id="budget-wc"
              value={selectedWcId}
              onChange={(e) => setWalletCurrencyId(e.target.value)}
              className="form-input"
            >
              {currencies.map((wc) => (
                <option key={wc.id} value={wc.id}>
                  {wc.currency}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group" style={{ flex: 1 }}>
            <label htmlFor="budget-category">{t('transactions.category')}</label>
            <select
              id="budget-category"
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="form-input"
              required
            >
              <option value="">{t('transactions.selectCategory')}</option>
              {expenseCategories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {getCategoryDisplayName(cat, t)}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="budget-amount">{t('budgets.limitAmount')}</label>
            <input
              id="budget-amount"
              type="text"
              inputMode="decimal"
              placeholder="0.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="form-input"
              required
            />
          </div>

          <button
            type="submit"
            disabled={createMutation.isPending}
            className="primary-button btn-inline"
          >
            <Plus size={16} />
            <span>{t('budgets.createButton')}</span>
          </button>
        </form>
      </section>

      {/* Budget List */}
      {budgetsQuery.isLoading ? (
        <div className="skeleton-grid">
          <div className="skeleton-card" />
          <div className="skeleton-card" />
        </div>
      ) : budgetsQuery.isError ? (
        <div className="alert-error" role="alert">
          {t('budgets.loadError')}
        </div>
      ) : !(budgetsQuery.data?.length ?? 0) ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            {t('budgets.emptyState')}
          </p>
        </div>
      ) : (
        <div className="currency-grid">
          {budgetsQuery.data?.map((b) => {
            const catLabel = getCategoryDisplayName(
              {
                name: b.category_name,
                is_system: Boolean(b.category_system_key),
                system_key: b.category_system_key,
              },
              t
            );
            const pct = Math.min(100, Number(b.percentage_used));
            const barColor =
              b.status === 'EXCEEDED'
                ? 'var(--danger)'
                : b.status === 'WARNING'
                  ? '#d97706'
                  : b.category_color || 'var(--accent)';

            return (
              <div key={b.id} className="currency-card">
                <div className="currency-card-top">
                  <div className="category-chip-info">
                    <span
                      className="category-icon-badge"
                      style={{ backgroundColor: b.category_color }}
                    >
                      <CategoryIcon icon={b.category_icon} size={15} />
                    </span>
                    <div>
                      <div className="category-name">{catLabel}</div>
                      <div className="muted" style={{ fontSize: '0.75rem' }}>
                        {b.month} · {b.currency}
                      </div>
                    </div>
                  </div>
                  <span
                    className={`status-pill budget-${b.status.toLowerCase()}`}
                  >
                    {t(`budgets.statuses.${b.status}`)}
                  </span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{ width: `${pct}%`, backgroundColor: barColor }}
                  />
                </div>

                <div className="budget-metrics">
                  <div>
                    <span className="muted">{t('budgets.spent')}: </span>
                    <strong>
                      {formatMoney(b.spent_amount, b.currency, language)}
                    </strong>
                  </div>
                  <div>
                    <span className="muted">{t('budgets.limitAmount')}: </span>
                    <strong>
                      {formatMoney(b.budget_amount, b.currency, language)}
                    </strong>
                  </div>
                  <div>
                    <span className="muted">{t('budgets.remaining')}: </span>
                    <strong>
                      {formatMoney(b.remaining_amount, b.currency, language)}
                    </strong>{' '}
                    ({b.percentage_used}%)
                  </div>
                </div>

                {b.status !== 'NORMAL' && (
                  <div
                    className={`budget-warning-note ${b.status.toLowerCase()}`}
                    role="status"
                  >
                    <AlertTriangle size={14} />
                    <span>
                      {b.status === 'EXCEEDED'
                        ? t('budgets.exceededWarning')
                        : t('budgets.approachingWarning')}
                    </span>
                  </div>
                )}

                {editingId === b.id ? (
                  <div className="inline-edit-row">
                    <input
                      type="text"
                      inputMode="decimal"
                      aria-label={t('budgets.limitAmount')}
                      value={editingAmount}
                      onChange={(e) => setEditingAmount(e.target.value)}
                      className="form-input"
                    />
                    <button
                      type="button"
                      onClick={() => void handleSaveEdit(b.id)}
                      className="primary-button btn-inline"
                    >
                      {t('common.save')}
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="control-button"
                    >
                      {t('common.cancel')}
                    </button>
                  </div>
                ) : (
                  <div className="card-actions-row">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(b.id);
                        setEditingAmount(b.budget_amount);
                      }}
                      className="control-button"
                    >
                      <Pencil size={14} />
                      <span>{t('common.edit')}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeactivate(b.id)}
                      className="control-button logout-button"
                    >
                      <Ban size={14} />
                      <span>{t('wallet.deactivate')}</span>
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
