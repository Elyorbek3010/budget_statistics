import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Archive, ArrowRight, Info, PiggyBank, Plus } from 'lucide-react';
import type { SupportedCurrency } from '../../../shared/types/common';
import {
  formatMoney,
  isValidPositiveDecimal,
} from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import { parseApiError } from '../../auth/api/authApi';
import { useWalletQuery } from '../../wallet/api/walletApi';
import {
  useArchiveSavingsGoalMutation,
  useCreateGoalEntryMutation,
  useCreateSavingsGoalMutation,
  useSavingsGoalsQuery,
} from '../api/savingsApi';
import type { SavingsEntryType, SavingsGoalStatus } from '../types';

export function SavingsGoalsPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const [currencyFilter, setCurrencyFilter] = useState<SupportedCurrency | ''>(
    ''
  );
  const [statusFilter, setStatusFilter] = useState<SavingsGoalStatus | ''>('');

  const [name, setName] = useState('');
  const [walletCurrencyId, setWalletCurrencyId] = useState('');
  const [targetAmount, setTargetAmount] = useState('');
  const [targetDate, setTargetDate] = useState('');
  const [description, setDescription] = useState('');

  const [entryGoalId, setEntryGoalId] = useState<string | null>(null);
  const [entryType, setEntryType] = useState<SavingsEntryType>('CONTRIBUTION');
  const [entryAmount, setEntryAmount] = useState('');
  const [entryDate, setEntryDate] = useState(
    () => new Date().toISOString().split('T')[0]
  );
  const [entryDescription, setEntryDescription] = useState('');

  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const goalsQuery = useSavingsGoalsQuery({
    currency: currencyFilter || undefined,
    status: statusFilter || undefined,
  });
  const walletQuery = useWalletQuery();
  const createGoalMutation = useCreateSavingsGoalMutation();
  const archiveGoalMutation = useArchiveSavingsGoalMutation();
  const createEntryMutation = useCreateGoalEntryMutation();

  const currencies = walletQuery.data?.currencies ?? [];
  const selectedWcId = walletCurrencyId || currencies[0]?.id || '';

  const handleCreateGoal = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!name.trim() || !selectedWcId) return;
    if (!isValidPositiveDecimal(targetAmount)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await createGoalMutation.mutateAsync({
        wallet_currency: selectedWcId,
        name: name.trim(),
        description: description.trim(),
        target_amount: targetAmount.trim(),
        target_date: targetDate || null,
      });
      setName('');
      setTargetAmount('');
      setTargetDate('');
      setDescription('');
      setFeedback({ type: 'success', text: t('savings.goalCreated') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleRecordEntry = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!entryGoalId) return;
    setFeedback(null);
    if (!isValidPositiveDecimal(entryAmount)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await createEntryMutation.mutateAsync({
        goalId: entryGoalId,
        payload: {
          entry_type: entryType,
          amount: entryAmount.trim(),
          entry_date: entryDate,
          description: entryDescription.trim(),
        },
      });
      setEntryGoalId(null);
      setEntryAmount('');
      setEntryDescription('');
      setFeedback({ type: 'success', text: t('savings.entryRecorded') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleArchive = async (goalId: string) => {
    setFeedback(null);
    try {
      await archiveGoalMutation.mutateAsync(goalId);
      setFeedback({ type: 'success', text: t('savings.goalArchived') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('savings.title')}</h1>
        <p className="muted page-subtitle">{t('savings.subtitle')}</p>
      </div>

      <div className="info-banner" role="note">
        <Info size={18} />
        <span>{t('savings.allocationNotice')}</span>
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
            <label htmlFor="sav-filter-currency">
              {t('transactions.currency')}
            </label>
            <select
              id="sav-filter-currency"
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

          <div className="form-group">
            <label htmlFor="sav-filter-status">
              {t('transactions.status')}
            </label>
            <select
              id="sav-filter-status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as SavingsGoalStatus | '')
              }
              className="form-input"
            >
              <option value="">{t('transactions.allStatuses')}</option>
              <option value="ACTIVE">{t('savings.statuses.ACTIVE')}</option>
              <option value="COMPLETED">
                {t('savings.statuses.COMPLETED')}
              </option>
              <option value="ARCHIVED">{t('savings.statuses.ARCHIVED')}</option>
            </select>
          </div>
        </div>
      </section>

      {/* Create Goal */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('savings.createTitle')}</h2>
        <form onSubmit={handleCreateGoal} className="auth-form">
          <div className="filters-grid">
            <div className="form-group">
              <label htmlFor="sav-name">{t('savings.goalName')}</label>
              <input
                id="sav-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="sav-currency">{t('transactions.currency')}</label>
              <select
                id="sav-currency"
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

            <div className="form-group">
              <label htmlFor="sav-target">{t('savings.targetAmount')}</label>
              <input
                id="sav-target"
                type="text"
                inputMode="decimal"
                placeholder="0.00"
                value={targetAmount}
                onChange={(e) => setTargetAmount(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="sav-date">{t('savings.targetDate')}</label>
              <input
                id="sav-date"
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="form-input"
              />
            </div>
          </div>

          <div className="inline-form">
            <div className="form-group" style={{ flex: 1 }}>
              <label htmlFor="sav-desc">{t('transactions.description')}</label>
              <input
                id="sav-desc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="form-input"
              />
            </div>

            <button
              type="submit"
              disabled={createGoalMutation.isPending}
              className="primary-button btn-inline"
            >
              <Plus size={16} />
              <span>{t('savings.createButton')}</span>
            </button>
          </div>
        </form>
      </section>

      {/* Goals List */}
      {goalsQuery.isLoading ? (
        <div className="skeleton-grid">
          <div className="skeleton-card" />
          <div className="skeleton-card" />
        </div>
      ) : goalsQuery.isError ? (
        <div className="alert-error" role="alert">
          {t('savings.loadError')}
        </div>
      ) : !(goalsQuery.data?.length ?? 0) ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            {t('savings.emptyState')}
          </p>
        </div>
      ) : (
        <div className="currency-grid">
          {goalsQuery.data?.map((goal) => {
            const pct = Math.min(100, Number(goal.progress_percentage));
            return (
              <div key={goal.id} className="currency-card">
                <div className="currency-card-top">
                  <div className="section-title-group">
                    <PiggyBank size={18} />
                    <strong>{goal.name}</strong>
                  </div>
                  <span
                    className={`status-pill goal-${goal.status.toLowerCase()}`}
                  >
                    {t(`savings.statuses.${goal.status}`)}
                  </span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${pct}%`,
                      backgroundColor:
                        goal.status === 'COMPLETED'
                          ? 'var(--success)'
                          : 'var(--accent)',
                    }}
                  />
                </div>

                <div className="budget-metrics">
                  <div>
                    <span className="muted">{t('savings.saved')}: </span>
                    <strong>
                      {formatMoney(goal.saved_amount, goal.currency, language)}
                    </strong>{' '}
                    ({goal.progress_percentage}%)
                  </div>
                  <div>
                    <span className="muted">{t('savings.targetAmount')}: </span>
                    <strong>
                      {formatMoney(goal.target_amount, goal.currency, language)}
                    </strong>
                  </div>
                  <div>
                    <span className="muted">{t('savings.remaining')}: </span>
                    <strong>
                      {formatMoney(
                        goal.remaining_amount,
                        goal.currency,
                        language
                      )}
                    </strong>
                  </div>
                  {goal.target_date && (
                    <div className="muted">
                      {t('savings.targetDate')}: {goal.target_date}
                    </div>
                  )}
                </div>

                <div className="card-actions-row">
                  {!goal.is_archived && (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setEntryGoalId(goal.id);
                          setEntryType('CONTRIBUTION');
                        }}
                        className="primary-button btn-inline"
                      >
                        {t('savings.contribute')}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setEntryGoalId(goal.id);
                          setEntryType('WITHDRAWAL');
                        }}
                        className="control-button"
                      >
                        {t('savings.withdraw')}
                      </button>
                    </>
                  )}
                  <Link
                    to={`/savings-goals/${goal.id}`}
                    className="control-button"
                    style={{ textDecoration: 'none' }}
                  >
                    <span>{t('savings.details')}</span>
                    <ArrowRight size={14} />
                  </Link>
                  {!goal.is_archived && (
                    <button
                      type="button"
                      aria-label={t('savings.archive')}
                      onClick={() => void handleArchive(goal.id)}
                      className="icon-button danger"
                    >
                      <Archive size={15} />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Entry Modal */}
      {entryGoalId && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="entry-modal-title"
        >
          <div className="modal-card modal-card-sm">
            <h2 id="entry-modal-title" style={{ marginTop: 0 }}>
              {entryType === 'CONTRIBUTION'
                ? t('savings.contributeTitle')
                : t('savings.withdrawTitle')}
            </h2>
            <form onSubmit={handleRecordEntry} className="auth-form">
              <div className="form-group">
                <label htmlFor="entry-amount">{t('transactions.amount')}</label>
                <input
                  id="entry-amount"
                  type="text"
                  inputMode="decimal"
                  value={entryAmount}
                  onChange={(e) => setEntryAmount(e.target.value)}
                  className="form-input"
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="entry-date">{t('savings.entryDate')}</label>
                <input
                  id="entry-date"
                  type="date"
                  value={entryDate}
                  onChange={(e) => setEntryDate(e.target.value)}
                  className="form-input"
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="entry-desc">
                  {t('transactions.description')}
                </label>
                <input
                  id="entry-desc"
                  type="text"
                  value={entryDescription}
                  onChange={(e) => setEntryDescription(e.target.value)}
                  className="form-input"
                />
              </div>

              <div className="modal-actions">
                <button
                  type="button"
                  onClick={() => setEntryGoalId(null)}
                  className="control-button"
                >
                  {t('common.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={createEntryMutation.isPending}
                  className="primary-button btn-inline"
                >
                  {t('common.save')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
