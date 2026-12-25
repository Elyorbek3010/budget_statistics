import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ArrowDownLeft, ArrowUpRight, Plus, Wallet } from 'lucide-react';
import { useAuthStore } from '../../../store/useAuthStore';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import type { SupportedCurrency } from '../../../shared/types/common';
import {
  formatDateTime,
  formatMoney,
  getCurrentMonthStartIso,
} from '../../../shared/utils/formatters';
import type { CategoryItem } from '../../categories/types';
import { useCategoriesQuery } from '../../categories/api/categoryApi';
import { getCategoryDisplayName } from '../../categories/utils/categoryHelpers';
import { useTransactionsQuery } from '../../transactions/api/transactionApi';
import { TransactionModal } from '../../transactions/components/TransactionModal';
import type { TransactionType } from '../../transactions/types';
import { useWalletQuery } from '../../wallet/api/walletApi';

function addDecimalStrings(a: string, b: string): string {
  const toScaled = (val: string): bigint => {
    const [whole = '0', frac = ''] = val.trim().split('.');
    const paddedFrac = (frac + '0000').slice(0, 4);
    return BigInt(whole || '0') * 10000n + BigInt(paddedFrac);
  };
  const sum = toScaled(a) + toScaled(b);
  const wholePart = sum / 10000n;
  const fracPart = String(sum % 10000n).padStart(4, '0');
  return `${wholePart}.${fracPart}`;
}

export function OverviewPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const language = usePreferencesStore((state) => state.language);

  const [modalOpen, setModalOpen] = useState(false);
  const [modalType, setModalType] = useState<TransactionType>('INCOME');

  const monthStartIso = useMemo(() => getCurrentMonthStartIso(), []);

  const walletQuery = useWalletQuery();
  const recentTxQuery = useTransactionsQuery({ page: 1 });
  const monthlyTxQuery = useTransactionsQuery({
    date_from: monthStartIso,
    is_voided: false,
  });
  const categoriesQuery = useCategoriesQuery();

  const categoryMap = useMemo(() => {
    const map = new Map<string, CategoryItem>();
    for (const cat of categoriesQuery.data ?? []) {
      map.set(cat.id, cat);
    }
    return map;
  }, [categoriesQuery.data]);

  const monthlyTotalsByCurrency = useMemo(() => {
    const totals: Partial<
      Record<SupportedCurrency, { income: string; expense: string }>
    > = {};
    for (const tx of monthlyTxQuery.data?.results ?? []) {
      const entry = totals[tx.currency] ?? {
        income: '0.0000',
        expense: '0.0000',
      };
      if (tx.transaction_type === 'INCOME') {
        entry.income = addDecimalStrings(entry.income, tx.amount);
      } else {
        entry.expense = addDecimalStrings(entry.expense, tx.amount);
      }
      totals[tx.currency] = entry;
    }
    return totals;
  }, [monthlyTxQuery.data]);

  const displayName = user
    ? [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email
    : '';

  const openQuickModal = (type: TransactionType) => {
    setModalType(type);
    setModalOpen(true);
  };

  return (
    <div className="page-stack">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">{t('overview.title')}</h1>
          <p className="muted page-subtitle">
            {t('overview.subtitle', { name: displayName })}
          </p>
        </div>

        <div className="quick-actions">
          <button
            type="button"
            className="primary-button btn-inline"
            onClick={() => openQuickModal('INCOME')}
          >
            <Plus size={16} />
            <span>{t('overview.quickAddIncome')}</span>
          </button>
          <button
            type="button"
            className="control-button btn-inline"
            onClick={() => openQuickModal('EXPENSE')}
          >
            <Plus size={16} />
            <span>{t('overview.quickAddExpense')}</span>
          </button>
        </div>
      </div>

      {/* Wallet Balances */}
      <section className="card">
        <div className="section-header">
          <div className="section-title-group">
            <Wallet size={18} />
            <h2>
              {walletQuery.data?.name ?? t('overview.walletBalances')}
            </h2>
          </div>
          <Link to="/wallet" className="text-link">
            {t('overview.viewAll')}
          </Link>
        </div>

        {walletQuery.isLoading ? (
          <div className="skeleton-grid">
            <div className="skeleton-card" />
            <div className="skeleton-card" />
          </div>
        ) : walletQuery.isError ? (
          <div className="alert-error" role="alert">
            {t('overview.loadError')}
          </div>
        ) : !walletQuery.data?.currencies.length ? (
          <p className="muted">{t('overview.noCurrencies')}</p>
        ) : (
          <div className="currency-grid">
            {walletQuery.data.currencies.map((wc) => {
              const monthStats = monthlyTotalsByCurrency[wc.currency] ?? {
                income: '0.0000',
                expense: '0.0000',
              };
              return (
                <div key={wc.id} className="currency-card">
                  <div className="currency-card-top">
                    <span className="currency-code-badge">{wc.currency}</span>
                    <span
                      className={`status-pill ${
                        wc.is_active ? 'active' : 'inactive'
                      }`}
                    >
                      {wc.is_active ? t('common.active') : t('common.inactive')}
                    </span>
                  </div>
                  <div className="currency-balance-value">
                    {formatMoney(wc.current_balance, wc.currency, language)}
                  </div>
                  <div className="currency-sub-metrics">
                    <div className="metric-line income">
                      <ArrowDownLeft size={14} />
                      <span>{t('overview.monthlyIncome')}:</span>
                      <strong>
                        {formatMoney(monthStats.income, wc.currency, language)}
                      </strong>
                    </div>
                    <div className="metric-line expense">
                      <ArrowUpRight size={14} />
                      <span>{t('overview.monthlyExpenses')}:</span>
                      <strong>
                        {formatMoney(monthStats.expense, wc.currency, language)}
                      </strong>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Recent Transactions */}
      <section className="card">
        <div className="section-header">
          <h2>{t('overview.recentTransactions')}</h2>
          <Link to="/transactions" className="text-link">
            {t('overview.viewAll')}
          </Link>
        </div>

        {recentTxQuery.isLoading ? (
          <div className="skeleton-list">
            <div className="skeleton-row" />
            <div className="skeleton-row" />
            <div className="skeleton-row" />
          </div>
        ) : recentTxQuery.isError ? (
          <div className="alert-error" role="alert">
            {t('transactions.loadError')}
          </div>
        ) : !recentTxQuery.data?.results.length ? (
          <p className="muted">{t('overview.noTransactions')}</p>
        ) : (
          <div className="recent-list">
            {recentTxQuery.data.results.slice(0, 5).map((tx) => {
              const cat = categoryMap.get(tx.category);
              const catName = cat
                ? getCategoryDisplayName(cat, t)
                : tx.category_name;
              return (
                <div
                  key={tx.id}
                  className={`recent-row ${tx.is_voided ? 'voided' : ''}`}
                >
                  <div className="recent-row-main">
                    <span className="recent-title">{catName}</span>
                    <span className="muted recent-meta">
                      {tx.description ? `${tx.description} · ` : ''}
                      {formatDateTime(tx.transaction_date, language)}
                    </span>
                  </div>
                  <div className="recent-row-right">
                    <span
                      className={`amount-text ${
                        tx.transaction_type === 'INCOME' ? 'income' : 'expense'
                      }`}
                    >
                      {tx.transaction_type === 'INCOME' ? '+' : '-'}
                      {formatMoney(tx.amount, tx.currency, language)}
                    </span>
                    {tx.is_voided && (
                      <span className="status-pill voided">
                        {t('transactions.statusVoided')}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <TransactionModal
        isOpen={modalOpen}
        initialType={modalType}
        onClose={() => setModalOpen(false)}
      />
    </div>
  );
}
