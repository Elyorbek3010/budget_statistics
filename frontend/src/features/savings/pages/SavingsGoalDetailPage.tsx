import { useEffect, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ArrowLeft, Ban } from 'lucide-react';
import {
  formatMoney,
  isValidPositiveDecimal,
} from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import { parseApiError } from '../../auth/api/authApi';
import {
  useSavingsGoalEntriesQuery,
  useSavingsGoalQuery,
  useUpdateSavingsGoalMutation,
  useVoidGoalEntryMutation,
} from '../api/savingsApi';

export function SavingsGoalDetailPage() {
  const { goalId = '' } = useParams();
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const goalQuery = useSavingsGoalQuery(goalId);
  const entriesQuery = useSavingsGoalEntriesQuery(goalId);
  const updateGoalMutation = useUpdateSavingsGoalMutation();
  const voidEntryMutation = useVoidGoalEntryMutation();

  const [name, setName] = useState('');
  const [targetAmount, setTargetAmount] = useState('');
  const [targetDate, setTargetDate] = useState('');
  const [description, setDescription] = useState('');
  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  useEffect(() => {
    if (goalQuery.data) {
      setName(goalQuery.data.name);
      setTargetAmount(goalQuery.data.target_amount);
      setTargetDate(goalQuery.data.target_date ?? '');
      setDescription(goalQuery.data.description);
    }
  }, [goalQuery.data]);

  const handleUpdate = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!isValidPositiveDecimal(targetAmount)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await updateGoalMutation.mutateAsync({
        goalId,
        payload: {
          name: name.trim(),
          target_amount: targetAmount.trim(),
          target_date: targetDate || null,
          description: description.trim(),
        },
      });
      setFeedback({ type: 'success', text: t('savings.goalUpdated') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleVoidEntry = async (entryId: string) => {
    setFeedback(null);
    try {
      await voidEntryMutation.mutateAsync({ goalId, entryId });
      setFeedback({ type: 'success', text: t('savings.entryVoided') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  if (goalQuery.isLoading) {
    return (
      <div className="card">
        <p className="muted">{t('common.loading')}</p>
      </div>
    );
  }

  if (goalQuery.isError || !goalQuery.data) {
    return (
      <div className="alert-error" role="alert">
        {t('savings.loadError')}
      </div>
    );
  }

  const goal = goalQuery.data;

  return (
    <div className="page-stack">
      <div>
        <Link to="/savings-goals" className="text-link">
          <ArrowLeft size={14} /> {t('savings.backToList')}
        </Link>
        <h1 className="page-title" style={{ marginTop: '0.5rem' }}>
          {goal.name}
        </h1>
        <p className="muted page-subtitle">
          {formatMoney(goal.saved_amount, goal.currency, language)} /{' '}
          {formatMoney(goal.target_amount, goal.currency, language)} (
          {goal.progress_percentage}%)
        </p>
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

      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('savings.editGoalTitle')}</h2>
        <form onSubmit={handleUpdate} className="auth-form">
          <div className="filters-grid">
            <div className="form-group">
              <label htmlFor="edit-goal-name">{t('savings.goalName')}</label>
              <input
                id="edit-goal-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="edit-goal-target">
                {t('savings.targetAmount')}
              </label>
              <input
                id="edit-goal-target"
                type="text"
                inputMode="decimal"
                value={targetAmount}
                onChange={(e) => setTargetAmount(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="edit-goal-date">{t('savings.targetDate')}</label>
              <input
                id="edit-goal-date"
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="form-input"
              />
            </div>
          </div>

          <div className="inline-form">
            <div className="form-group" style={{ flex: 1 }}>
              <label htmlFor="edit-goal-desc">
                {t('transactions.description')}
              </label>
              <input
                id="edit-goal-desc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="form-input"
              />
            </div>
            <button
              type="submit"
              disabled={updateGoalMutation.isPending}
              className="primary-button btn-inline"
            >
              {t('common.save')}
            </button>
          </div>
        </form>
      </section>

      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('savings.entriesHistory')}</h2>
        {entriesQuery.isLoading ? (
          <p className="muted">{t('common.loading')}</p>
        ) : !(entriesQuery.data?.length ?? 0) ? (
          <p className="muted" style={{ margin: 0 }}>
            {t('savings.emptyEntries')}
          </p>
        ) : (
          <div className="recent-list">
            {entriesQuery.data?.map((entry) => (
              <div
                key={entry.id}
                className={`recent-row ${entry.is_voided ? 'voided' : ''}`}
              >
                <div className="recent-row-main">
                  <span className="recent-title">
                    {entry.entry_type === 'CONTRIBUTION'
                      ? t('savings.contribution')
                      : t('savings.withdrawal')}
                  </span>
                  <span className="muted recent-meta">
                    {entry.entry_date}
                    {entry.description ? ` · ${entry.description}` : ''}
                  </span>
                </div>
                <div className="recent-row-right">
                  <span
                    className={`amount-text ${
                      entry.entry_type === 'CONTRIBUTION' ? 'income' : 'expense'
                    }`}
                  >
                    {entry.entry_type === 'CONTRIBUTION' ? '+' : '-'}
                    {formatMoney(entry.amount, goal.currency, language)}
                  </span>
                  {entry.is_voided ? (
                    <span className="status-pill voided">
                      {t('transactions.statusVoided')}
                    </span>
                  ) : (
                    <button
                      type="button"
                      aria-label={t('transactions.void')}
                      onClick={() => void handleVoidEntry(entry.id)}
                      className="icon-button danger"
                    >
                      <Ban size={14} />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
