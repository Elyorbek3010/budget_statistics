import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  CheckCircle2,
  History,
  Pause,
  Pencil,
  Play,
  Plus,
  Repeat,
  XCircle,
} from 'lucide-react';
import type { SupportedCurrency } from '../../../shared/types/common';
import {
  formatDateTime,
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
  useCancelRecurringRuleMutation,
  useConfirmTemplateMutation,
  useCreateRecurringRuleMutation,
  useMonthlySummaryQuery,
  usePauseRecurringRuleMutation,
  useRecurringExecutionsQuery,
  useRecurringRulesQuery,
  useResumeRecurringRuleMutation,
  useUpdateRecurringRuleMutation,
} from '../api/recurringApi';
import type {
  RecurringFrequency,
  RecurringIncomeClassification,
  RecurringRule,
  RecurringStatus,
  RecurringTransactionType,
} from '../types';

function getTodayDateString(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

function getCurrentMonthString(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

function getDefaultTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
}

export function RecurringPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const [statusFilter, setStatusFilter] = useState<RecurringStatus | ''>('');
  const [typeFilter, setTypeFilter] = useState<RecurringTransactionType | ''>(
    ''
  );
  const [currencyFilter, setCurrencyFilter] = useState<SupportedCurrency | ''>(
    ''
  );

  const [transactionType, setTransactionType] =
    useState<RecurringTransactionType>('EXPENSE');
  const [incomeClassification, setIncomeClassification] =
    useState<RecurringIncomeClassification>('FIXED');
  const [walletCurrencyId, setWalletCurrencyId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [amount, setAmount] = useState('');
  const [description, setDescription] = useState('');
  const [frequency, setFrequency] = useState<RecurringFrequency>('MONTHLY');
  const [interval, setInterval] = useState('1');
  const [weekday, setWeekday] = useState('0');
  const [dayOfMonth, setDayOfMonth] = useState('1');
  const [startDate, setStartDate] = useState(getTodayDateString);
  const [startTime, setStartTime] = useState('09:00');
  const [timezoneName, setTimezoneName] = useState(getDefaultTimezone);
  const [endDate, setEndDate] = useState('');

  const [editingRuleId, setEditingRuleId] = useState<string | null>(null);
  const [editingAmount, setEditingAmount] = useState('');
  const [editingDescription, setEditingDescription] = useState('');
  const [selectedRuleIdForHistory, setSelectedRuleIdForHistory] = useState<
    string | null
  >(null);
  const [confirmingRuleId, setConfirmingRuleId] = useState<string | null>(null);
  const [confirmAmount, setConfirmAmount] = useState('');
  const [confirmDescription, setConfirmDescription] = useState('');

  const languageCurrency = usePreferencesStore((state) => state.currency);
  const [currentMonth] = useState(getCurrentMonthString);
  const summaryCurrency = currencyFilter || languageCurrency;

  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const rulesQuery = useRecurringRulesQuery({
    status: statusFilter || undefined,
    transaction_type: typeFilter || undefined,
    currency: currencyFilter || undefined,
  });
  const monthlySummaryQuery = useMonthlySummaryQuery(
    currentMonth,
    summaryCurrency
  );
  const walletQuery = useWalletQuery();
  const categoriesQuery = useCategoriesQuery({
    category_type: transactionType,
    is_active: true,
  });
  const executionsQuery = useRecurringExecutionsQuery(selectedRuleIdForHistory);

  const createMutation = useCreateRecurringRuleMutation();
  const updateMutation = useUpdateRecurringRuleMutation();
  const confirmMutation = useConfirmTemplateMutation();
  const pauseMutation = usePauseRecurringRuleMutation();
  const resumeMutation = useResumeRecurringRuleMutation();
  const cancelMutation = useCancelRecurringRuleMutation();

  const activeCurrencies = (walletQuery.data?.currencies ?? []).filter(
    (item) => item.is_active
  );
  const availableCategories = categoriesQuery.data ?? [];

  const effectiveWalletCurrencyId =
    walletCurrencyId || activeCurrencies[0]?.id || '';
  const effectiveCategoryId =
    availableCategories.some((cat) => cat.id === categoryId)
      ? categoryId
      : (availableCategories[0]?.id ?? '');

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);

    if (
      !effectiveWalletCurrencyId ||
      !effectiveCategoryId ||
      !isValidPositiveDecimal(amount)
    ) {
      setFeedback({ type: 'error', text: t('recurring.validationError') });
      return;
    }

    const parsedInterval = Number.parseInt(interval, 10);
    if (!Number.isFinite(parsedInterval) || parsedInterval < 1) {
      setFeedback({ type: 'error', text: t('recurring.validationError') });
      return;
    }

    try {
      await createMutation.mutateAsync({
        wallet_currency: effectiveWalletCurrencyId,
        category: effectiveCategoryId,
        transaction_type: transactionType,
        income_classification:
          transactionType === 'INCOME' ? incomeClassification : null,
        amount: amount.trim(),
        description: description.trim(),
        frequency,
        interval: parsedInterval,
        weekday: frequency === 'WEEKLY' ? Number.parseInt(weekday, 10) : null,
        day_of_month:
          frequency === 'MONTHLY' ? Number.parseInt(dayOfMonth, 10) : null,
        start_date: startDate,
        start_time: startTime.length === 5 ? `${startTime}:00` : startTime,
        timezone_name: timezoneName.trim() || 'UTC',
        end_date: endDate || null,
      });
      setAmount('');
      setDescription('');
      setEndDate('');
      setFeedback({ type: 'success', text: t('recurring.createSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const handleStartEdit = (rule: RecurringRule) => {
    setEditingRuleId(rule.id);
    setEditingAmount(rule.amount);
    setEditingDescription(rule.description);
    setFeedback(null);
  };

  const handleSaveEdit = async (ruleId: string) => {
    setFeedback(null);
    if (!isValidPositiveDecimal(editingAmount)) {
      setFeedback({ type: 'error', text: t('recurring.validationError') });
      return;
    }
    try {
      await updateMutation.mutateAsync({
        ruleId,
        payload: {
          amount: editingAmount.trim(),
          description: editingDescription.trim(),
        },
      });
      setEditingRuleId(null);
      setFeedback({ type: 'success', text: t('recurring.updateSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const handlePause = async (ruleId: string) => {
    setFeedback(null);
    try {
      await pauseMutation.mutateAsync(ruleId);
      setFeedback({ type: 'success', text: t('recurring.pauseSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const handleResume = async (ruleId: string) => {
    setFeedback(null);
    try {
      await resumeMutation.mutateAsync(ruleId);
      setFeedback({ type: 'success', text: t('recurring.resumeSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const handleCancel = async (ruleId: string) => {
    setFeedback(null);
    try {
      await cancelMutation.mutateAsync(ruleId);
      setFeedback({ type: 'success', text: t('recurring.cancelSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const handleOpenConfirm = (rule: RecurringRule) => {
    setConfirmingRuleId(rule.id);
    setConfirmAmount(rule.amount);
    setConfirmDescription(rule.description);
    setFeedback(null);
  };

  const handleConfirmTemplate = async (ruleId: string) => {
    setFeedback(null);
    if (!isValidPositiveDecimal(confirmAmount)) {
      setFeedback({ type: 'error', text: t('recurring.validationError') });
      return;
    }
    try {
      await confirmMutation.mutateAsync({
        ruleId,
        payload: {
          amount: confirmAmount.trim(),
          description: confirmDescription.trim(),
        },
      });
      setConfirmingRuleId(null);
      setFeedback({ type: 'success', text: t('recurring.confirmSuccess') });
    } catch (error) {
      setFeedback({
        type: 'error',
        text: parseApiError(error, t('recurring.loadError')).message,
      });
    }
  };

  const statusBadgeClass = (status: RecurringStatus): string => {
    if (status === 'ACTIVE') return 'badge badge-income';
    if (status === 'PAUSED') return 'badge badge-warning';
    if (status === 'COMPLETED') return 'badge badge-neutral';
    return 'badge badge-danger';
  };

  const rules = rulesQuery.data ?? [];
  const summary = monthlySummaryQuery.data;

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">{t('recurring.title')}</h1>
          <p className="page-subtitle">{t('recurring.subtitle')}</p>
        </div>
      </div>

      <div className="info-banner" role="note">
        <CheckCircle2 size={16} />
        <span>{t('recurring.manualNotice')}</span>
      </div>

      {summary && (
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              {t('recurring.monthlySummaryTitle')} ({summary.month} ·{' '}
              {summary.currency})
            </h2>
          </div>
          <div className="budget-metrics">
            <div>
              <span className="metric-label">
                {t('recurring.monthlySalaryLabel')}
              </span>
              <strong>
                {formatMoney(summary.monthly_salary, summary.currency, language)}
              </strong>
            </div>
            <div>
              <span className="metric-label">
                {t('recurring.plannedExpensesLabel')}
              </span>
              <strong>
                {formatMoney(
                  summary.planned_expenses,
                  summary.currency,
                  language
                )}
              </strong>
            </div>
            <div>
              <span className="metric-label">
                {t('recurring.actualExpensesLabel')}
              </span>
              <strong>
                {formatMoney(
                  summary.actual_expenses,
                  summary.currency,
                  language
                )}
              </strong>
            </div>
            <div>
              <span className="metric-label">
                {t('recurring.remainingPlannedLabel')}
              </span>
              <strong>
                {formatMoney(
                  summary.remaining_planned_allocation,
                  summary.currency,
                  language
                )}
              </strong>
            </div>
            <div>
              <span className="metric-label">
                {t('recurring.savingsAllocationLabel')}
              </span>
              <strong>
                {formatMoney(
                  summary.savings_allocation,
                  summary.currency,
                  language
                )}
              </strong>
            </div>
            <div>
              <span className="metric-label">
                {t('recurring.walletBalanceLabel')}
              </span>
              <strong>
                {formatMoney(
                  summary.actual_wallet_balance,
                  summary.currency,
                  language
                )}
              </strong>
            </div>
          </div>

          {summary.top_spending_categories.length > 0 && (
            <div className="execution-history-box">
              <h3>{t('recurring.topCategoriesTitle')}</h3>
              <ul className="execution-list">
                {summary.top_spending_categories.map((cat) => (
                  <li key={cat.category_id} className="execution-item">
                    <span>
                      {getCategoryDisplayName(
                        {
                          name: cat.category_name,
                          system_key: cat.category_system_key,
                          is_system: Boolean(cat.category_system_key),
                        },
                        t
                      )}
                    </span>
                    <strong>
                      {formatMoney(cat.total_amount, summary.currency, language)}{' '}
                      ({cat.percentage}%)
                    </strong>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {feedback && (
        <div
          className={`alert ${
            feedback.type === 'success' ? 'alert-success' : 'alert-error'
          }`}
          role="alert"
        >
          {feedback.text}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">{t('recurring.createTitle')}</h2>
        </div>
        <form onSubmit={handleCreate} className="form-grid">
          <div className="form-field">
            <label htmlFor="rec-type">{t('recurring.typeLabel')}</label>
            <select
              id="rec-type"
              value={transactionType}
              onChange={(e) => {
                setTransactionType(e.target.value as RecurringTransactionType);
                setCategoryId('');
              }}
            >
              <option value="EXPENSE">{t('transactions.expense')}</option>
              <option value="INCOME">{t('transactions.income')}</option>
            </select>
          </div>

          {transactionType === 'INCOME' && (
            <div className="form-field">
              <label htmlFor="rec-classification">
                {t('transactions.incomeClassification')}
              </label>
              <select
                id="rec-classification"
                value={incomeClassification}
                onChange={(e) =>
                  setIncomeClassification(
                    e.target.value as RecurringIncomeClassification
                  )
                }
              >
                <option value="FIXED">{t('transactions.fixed')}</option>
                <option value="VARIABLE">{t('transactions.variable')}</option>
                <option value="OTHER">{t('transactions.other')}</option>
              </select>
            </div>
          )}

          <div className="form-field">
            <label htmlFor="rec-currency">{t('recurring.currencyLabel')}</label>
            <select
              id="rec-currency"
              value={effectiveWalletCurrencyId}
              onChange={(e) => setWalletCurrencyId(e.target.value)}
            >
              {activeCurrencies.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.currency}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="rec-category">{t('recurring.categoryLabel')}</label>
            <select
              id="rec-category"
              value={effectiveCategoryId}
              onChange={(e) => setCategoryId(e.target.value)}
            >
              {availableCategories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {getCategoryDisplayName(cat, t)}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="rec-amount">{t('recurring.amountLabel')}</label>
            <input
              id="rec-amount"
              type="text"
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="0.00"
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="rec-description">
              {t('recurring.descriptionLabel')}
            </label>
            <input
              id="rec-description"
              type="text"
              maxLength={500}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={t('recurring.descriptionPlaceholder')}
            />
          </div>

          <div className="form-field">
            <label htmlFor="rec-frequency">
              {t('recurring.frequencyLabel')}
            </label>
            <select
              id="rec-frequency"
              value={frequency}
              onChange={(e) =>
                setFrequency(e.target.value as RecurringFrequency)
              }
            >
              <option value="DAILY">{t('recurring.frequencies.DAILY')}</option>
              <option value="WEEKLY">
                {t('recurring.frequencies.WEEKLY')}
              </option>
              <option value="MONTHLY">
                {t('recurring.frequencies.MONTHLY')}
              </option>
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="rec-interval">{t('recurring.intervalLabel')}</label>
            <input
              id="rec-interval"
              type="number"
              min={1}
              value={interval}
              onChange={(e) => setInterval(e.target.value)}
              required
            />
          </div>

          {frequency === 'WEEKLY' && (
            <div className="form-field">
              <label htmlFor="rec-weekday">{t('recurring.weekdayLabel')}</label>
              <select
                id="rec-weekday"
                value={weekday}
                onChange={(e) => setWeekday(e.target.value)}
              >
                <option value="0">{t('recurring.weekdays.0')}</option>
                <option value="1">{t('recurring.weekdays.1')}</option>
                <option value="2">{t('recurring.weekdays.2')}</option>
                <option value="3">{t('recurring.weekdays.3')}</option>
                <option value="4">{t('recurring.weekdays.4')}</option>
                <option value="5">{t('recurring.weekdays.5')}</option>
                <option value="6">{t('recurring.weekdays.6')}</option>
              </select>
            </div>
          )}

          {frequency === 'MONTHLY' && (
            <div className="form-field">
              <label htmlFor="rec-dom">{t('recurring.dayOfMonthLabel')}</label>
              <input
                id="rec-dom"
                type="number"
                min={1}
                max={31}
                value={dayOfMonth}
                onChange={(e) => setDayOfMonth(e.target.value)}
                required
              />
            </div>
          )}

          <div className="form-field">
            <label htmlFor="rec-start-date">
              {t('recurring.startDateLabel')}
            </label>
            <input
              id="rec-start-date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="rec-start-time">
              {t('recurring.startTimeLabel')}
            </label>
            <input
              id="rec-start-time"
              type="time"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="rec-timezone">
              {t('recurring.timezoneLabel')}
            </label>
            <input
              id="rec-timezone"
              type="text"
              value={timezoneName}
              onChange={(e) => setTimezoneName(e.target.value)}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="rec-end-date">{t('recurring.endDateLabel')}</label>
            <input
              id="rec-end-date"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={createMutation.isPending}
            >
              <Plus size={16} />
              <span>{t('recurring.createButton')}</span>
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">{t('recurring.rulesTitle')}</h2>
          <div className="filters-row">
            <select
              aria-label={t('recurring.filterStatus')}
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as RecurringStatus | '')
              }
            >
              <option value="">{t('recurring.allStatuses')}</option>
              <option value="ACTIVE">{t('recurring.statuses.ACTIVE')}</option>
              <option value="PAUSED">{t('recurring.statuses.PAUSED')}</option>
              <option value="COMPLETED">
                {t('recurring.statuses.COMPLETED')}
              </option>
              <option value="CANCELLED">
                {t('recurring.statuses.CANCELLED')}
              </option>
            </select>

            <select
              aria-label={t('recurring.filterType')}
              value={typeFilter}
              onChange={(e) =>
                setTypeFilter(e.target.value as RecurringTransactionType | '')
              }
            >
              <option value="">{t('recurring.allTypes')}</option>
              <option value="INCOME">{t('transactions.income')}</option>
              <option value="EXPENSE">{t('transactions.expense')}</option>
            </select>

            <select
              aria-label={t('recurring.filterCurrency')}
              value={currencyFilter}
              onChange={(e) =>
                setCurrencyFilter(e.target.value as SupportedCurrency | '')
              }
            >
              <option value="">{t('recurring.allCurrencies')}</option>
              <option value="UZS">UZS</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="RUB">RUB</option>
            </select>
          </div>
        </div>

        {rulesQuery.isLoading ? (
          <div className="empty-state">{t('common.loading')}</div>
        ) : rulesQuery.isError ? (
          <div className="alert alert-error">{t('recurring.loadError')}</div>
        ) : rules.length === 0 ? (
          <div className="empty-state">
            <Repeat size={28} />
            <p>{t('recurring.emptyState')}</p>
          </div>
        ) : (
          <div className="budget-list">
            {rules.map((rule) => (
              <div key={rule.id} className="budget-card">
                <div className="budget-card-top">
                  <div className="category-chip">
                    <CategoryIcon icon={rule.category_icon} />
                    <div>
                      <div className="budget-category-name">
                        {getCategoryDisplayName(
                          {
                            name: rule.category_name,
                            system_key: rule.category_system_key,
                            is_system: Boolean(rule.category_system_key),
                          },
                          t
                        )}
                      </div>
                      <div className="budget-meta">
                        {rule.description || t('recurring.noDescription')} ·{' '}
                        {t(`recurring.frequencies.${rule.frequency}`)} (×
                        {rule.interval}) · {rule.timezone_name}
                      </div>
                    </div>
                  </div>
                  <div className="budget-badges">
                    <span
                      className={
                        rule.transaction_type === 'INCOME'
                          ? 'badge badge-income'
                          : 'badge badge-expense'
                      }
                    >
                      {rule.transaction_type === 'INCOME'
                        ? t('transactions.income')
                        : t('transactions.expense')}
                    </span>
                    <span className={statusBadgeClass(rule.status)}>
                      {t(`recurring.statuses.${rule.status}`)}
                    </span>
                  </div>
                </div>

                {editingRuleId === rule.id ? (
                  <div className="inline-edit-row">
                    <input
                      type="text"
                      inputMode="decimal"
                      value={editingAmount}
                      onChange={(e) => setEditingAmount(e.target.value)}
                      aria-label={t('recurring.amountLabel')}
                    />
                    <input
                      type="text"
                      value={editingDescription}
                      onChange={(e) => setEditingDescription(e.target.value)}
                      aria-label={t('recurring.descriptionLabel')}
                    />
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => void handleSaveEdit(rule.id)}
                      disabled={updateMutation.isPending}
                    >
                      {t('common.save')}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setEditingRuleId(null)}
                    >
                      {t('common.cancel')}
                    </button>
                  </div>
                ) : (
                  <div className="budget-metrics">
                    <div>
                      <span className="metric-label">
                        {t('recurring.amountLabel')}
                      </span>
                      <strong>
                        {formatMoney(rule.amount, rule.currency, language)}
                      </strong>
                    </div>
                    <div>
                      <span className="metric-label">
                        {t('recurring.nextRunLabel')}
                      </span>
                      <strong>
                        {formatDateTime(rule.next_run_at, language)}
                      </strong>
                    </div>
                    <div>
                      <span className="metric-label">
                        {t('recurring.lastRunLabel')}
                      </span>
                      <strong>
                        {rule.last_run_at
                          ? formatDateTime(rule.last_run_at, language)
                          : '—'}
                      </strong>
                    </div>
                  </div>
                )}

                {rule.last_error_code && (
                  <div className="alert alert-error">
                    <AlertTriangle size={16} />
                    <span>
                      {t('recurring.lastErrorLabel')}: {rule.last_error_code}
                    </span>
                  </div>
                )}

                {confirmingRuleId === rule.id && (
                  <div className="inline-edit-row">
                    <input
                      type="text"
                      inputMode="decimal"
                      value={confirmAmount}
                      onChange={(e) => setConfirmAmount(e.target.value)}
                      aria-label={t('recurring.amountLabel')}
                    />
                    <input
                      type="text"
                      value={confirmDescription}
                      onChange={(e) => setConfirmDescription(e.target.value)}
                      aria-label={t('recurring.descriptionLabel')}
                    />
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => void handleConfirmTemplate(rule.id)}
                      disabled={confirmMutation.isPending}
                    >
                      {t('recurring.useTemplateButton')}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setConfirmingRuleId(null)}
                    >
                      {t('common.cancel')}
                    </button>
                  </div>
                )}

                <div className="budget-actions">
                  {rule.status !== 'CANCELLED' && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => handleOpenConfirm(rule)}
                    >
                      <CheckCircle2 size={14} />
                      <span>{t('recurring.useTemplateButton')}</span>
                    </button>
                  )}

                  {(rule.status === 'ACTIVE' || rule.status === 'PAUSED') && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleStartEdit(rule)}
                    >
                      <Pencil size={14} />
                      <span>{t('common.edit')}</span>
                    </button>
                  )}

                  {rule.status === 'ACTIVE' && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => void handlePause(rule.id)}
                      disabled={pauseMutation.isPending}
                    >
                      <Pause size={14} />
                      <span>{t('recurring.pauseButton')}</span>
                    </button>
                  )}

                  {rule.status === 'PAUSED' && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => void handleResume(rule.id)}
                      disabled={resumeMutation.isPending}
                    >
                      <Play size={14} />
                      <span>{t('recurring.resumeButton')}</span>
                    </button>
                  )}

                  {rule.status !== 'CANCELLED' &&
                    rule.status !== 'COMPLETED' && (
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={() => void handleCancel(rule.id)}
                        disabled={cancelMutation.isPending}
                      >
                        <XCircle size={14} />
                        <span>{t('recurring.cancelButton')}</span>
                      </button>
                    )}

                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      setSelectedRuleIdForHistory((prev) =>
                        prev === rule.id ? null : rule.id
                      )
                    }
                  >
                    <History size={14} />
                    <span>{t('recurring.historyButton')}</span>
                  </button>
                </div>

                {selectedRuleIdForHistory === rule.id && (
                  <div className="execution-history-box">
                    <h3>{t('recurring.executionsTitle')}</h3>
                    {executionsQuery.isLoading ? (
                      <p>{t('common.loading')}</p>
                    ) : (executionsQuery.data ?? []).length === 0 ? (
                      <p>{t('recurring.noExecutions')}</p>
                    ) : (
                      <ul className="execution-list">
                        {(executionsQuery.data ?? []).map((exec) => (
                          <li key={exec.id} className="execution-item">
                            <span>
                              {formatDateTime(exec.scheduled_for, language)}
                            </span>
                            <span
                              className={
                                exec.status === 'SUCCESS'
                                  ? 'badge badge-income'
                                  : 'badge badge-danger'
                              }
                            >
                              {exec.status}
                            </span>
                            {exec.error_code && (
                              <span className="error-code-tag">
                                {exec.error_code}
                              </span>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
