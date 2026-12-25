import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Ban, Pencil, Plus, Search } from 'lucide-react';
import type { SupportedCurrency } from '../../../shared/types/common';
import { formatDateTime, formatMoney } from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import type { CategoryItem } from '../../categories/types';
import { useCategoriesQuery } from '../../categories/api/categoryApi';
import { getCategoryDisplayName } from '../../categories/utils/categoryHelpers';
import {
  useTransactionsQuery,
  useVoidTransactionMutation,
} from '../api/transactionApi';
import { TransactionModal } from '../components/TransactionModal';
import { VoidConfirmModal } from '../components/VoidConfirmModal';
import type {
  IncomeClassification,
  TransactionFilters,
  TransactionItem,
  TransactionType,
} from '../types';

export function TransactionsPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [transactionType, setTransactionType] = useState<TransactionType | ''>(
    ''
  );
  const [categoryId, setCategoryId] = useState('');
  const [currency, setCurrency] = useState<SupportedCurrency | ''>('');
  const [classification, setClassification] = useState<
    IncomeClassification | ''
  >('');
  const [isVoidedFilter, setIsVoidedFilter] = useState<'' | 'true' | 'false'>(
    ''
  );
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<TransactionItem | null>(null);
  const [voidTarget, setVoidTarget] = useState<TransactionItem | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const dateRangeInvalid =
    Boolean(dateFrom && dateTo) && new Date(dateFrom) > new Date(dateTo);

  const filters: TransactionFilters = useMemo(
    () => ({
      page,
      search: search.trim() || undefined,
      transaction_type: transactionType || undefined,
      category: categoryId || undefined,
      currency: currency || undefined,
      income_classification: classification || undefined,
      is_voided:
        isVoidedFilter === '' ? undefined : isVoidedFilter === 'true',
      date_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
      date_to: dateTo
        ? new Date(`${dateTo}T23:59:59`).toISOString()
        : undefined,
    }),
    [
      page,
      search,
      transactionType,
      categoryId,
      currency,
      classification,
      isVoidedFilter,
      dateFrom,
      dateTo,
    ]
  );

  const txQuery = useTransactionsQuery(filters);
  const categoriesQuery = useCategoriesQuery();
  const voidMutation = useVoidTransactionMutation();

  const categoryMap = useMemo(() => {
    const map = new Map<string, CategoryItem>();
    for (const cat of categoriesQuery.data ?? []) {
      map.set(cat.id, cat);
    }
    return map;
  }, [categoriesQuery.data]);

  const handleResetFilters = () => {
    setPage(1);
    setSearch('');
    setTransactionType('');
    setCategoryId('');
    setCurrency('');
    setClassification('');
    setIsVoidedFilter('');
    setDateFrom('');
    setDateTo('');
  };

  const handleConfirmVoid = async () => {
    if (!voidTarget) return;
    await voidMutation.mutateAsync(voidTarget.id);
    setVoidTarget(null);
    setFeedback(t('transactions.voidedSuccess'));
  };

  const results = txQuery.data?.results ?? [];
  const totalCount = txQuery.data?.count ?? 0;

  return (
    <div className="page-stack">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">{t('transactions.title')}</h1>
          <p className="muted page-subtitle">{t('transactions.subtitle')}</p>
        </div>

        <button
          type="button"
          className="primary-button btn-inline"
          onClick={() => {
            setEditingTx(null);
            setModalOpen(true);
          }}
        >
          <Plus size={16} />
          <span>{t('transactions.addTransaction')}</span>
        </button>
      </div>

      {feedback && (
        <div className="alert-success" role="status">
          {feedback}
        </div>
      )}

      {/* Filters */}
      <section className="card">
        <div className="filters-grid">
          <div className="search-input-wrap">
            <Search size={16} className="search-icon" />
            <input
              type="search"
              aria-label={t('transactions.searchPlaceholder')}
              placeholder={t('transactions.searchPlaceholder')}
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              className="form-input search-input"
            />
          </div>

          <select
            aria-label={t('transactions.type')}
            value={transactionType}
            onChange={(e) => {
              setPage(1);
              setTransactionType(e.target.value as TransactionType | '');
            }}
            className="form-input"
          >
            <option value="">{t('transactions.allTypes')}</option>
            <option value="INCOME">{t('transactions.income')}</option>
            <option value="EXPENSE">{t('transactions.expense')}</option>
          </select>

          <select
            aria-label={t('transactions.category')}
            value={categoryId}
            onChange={(e) => {
              setPage(1);
              setCategoryId(e.target.value);
            }}
            className="form-input"
          >
            <option value="">{t('transactions.allCategories')}</option>
            {(categoriesQuery.data ?? []).map((cat) => (
              <option key={cat.id} value={cat.id}>
                {getCategoryDisplayName(cat, t)}
              </option>
            ))}
          </select>

          <select
            aria-label={t('transactions.currency')}
            value={currency}
            onChange={(e) => {
              setPage(1);
              setCurrency(e.target.value as SupportedCurrency | '');
            }}
            className="form-input"
          >
            <option value="">{t('transactions.allCurrencies')}</option>
            <option value="UZS">UZS</option>
            <option value="USD">USD</option>
            <option value="EUR">EUR</option>
            <option value="RUB">RUB</option>
          </select>

          <select
            aria-label={t('transactions.classification')}
            value={classification}
            onChange={(e) => {
              setPage(1);
              setClassification(e.target.value as IncomeClassification | '');
            }}
            className="form-input"
          >
            <option value="">{t('transactions.allClassifications')}</option>
            <option value="FIXED">{t('transactions.classificationFixed')}</option>
            <option value="VARIABLE">
              {t('transactions.classificationVariable')}
            </option>
            <option value="OTHER">{t('transactions.classificationOther')}</option>
          </select>

          <select
            aria-label={t('transactions.status')}
            value={isVoidedFilter}
            onChange={(e) => {
              setPage(1);
              setIsVoidedFilter(e.target.value as '' | 'true' | 'false');
            }}
            className="form-input"
          >
            <option value="">{t('transactions.allStatuses')}</option>
            <option value="false">{t('transactions.statusActive')}</option>
            <option value="true">{t('transactions.statusVoided')}</option>
          </select>

          <input
            type="date"
            aria-label={t('transactions.dateFrom')}
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            className="form-input"
          />

          <input
            type="date"
            aria-label={t('transactions.dateTo')}
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            className="form-input"
          />

          <button
            type="button"
            onClick={handleResetFilters}
            className="control-button"
          >
            {t('transactions.resetFilters')}
          </button>
        </div>

        {dateRangeInvalid && (
          <div
            className="alert-error"
            role="alert"
            style={{ marginTop: '0.75rem', marginBottom: 0 }}
          >
            {t('transactions.errors.invalidDateRange')}
          </div>
        )}
      </section>

      {/* Results */}
      <section className="card">
        {txQuery.isLoading ? (
          <div className="skeleton-list">
            <div className="skeleton-row" />
            <div className="skeleton-row" />
            <div className="skeleton-row" />
          </div>
        ) : txQuery.isError ? (
          <div className="alert-error" role="alert">
            {t('transactions.loadError')}
          </div>
        ) : results.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
            {t('transactions.emptyState')}
          </p>
        ) : (
          <>
            <div className="table-responsive">
              <table className="tx-table">
                <thead>
                  <tr>
                    <th>{t('transactions.date')}</th>
                    <th>{t('transactions.category')}</th>
                    <th>{t('transactions.description')}</th>
                    <th>{t('transactions.type')}</th>
                    <th>{t('transactions.amount')}</th>
                    <th>{t('transactions.status')}</th>
                    <th>{t('transactions.actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((tx) => {
                    const cat = categoryMap.get(tx.category);
                    const catName = cat
                      ? getCategoryDisplayName(cat, t)
                      : tx.category_name;
                    return (
                      <tr
                        key={tx.id}
                        className={tx.is_voided ? 'tx-row-voided' : ''}
                      >
                        <td>{formatDateTime(tx.transaction_date, language)}</td>
                        <td>{catName}</td>
                        <td>{tx.description || '—'}</td>
                        <td>
                          <span
                            className={`status-pill ${
                              tx.transaction_type === 'INCOME'
                                ? 'income'
                                : 'expense'
                            }`}
                          >
                            {tx.transaction_type === 'INCOME'
                              ? t('transactions.income')
                              : t('transactions.expense')}
                          </span>
                        </td>
                        <td>
                          <span
                            className={`amount-text ${
                              tx.transaction_type === 'INCOME'
                                ? 'income'
                                : 'expense'
                            }`}
                          >
                            {tx.transaction_type === 'INCOME' ? '+' : '-'}
                            {formatMoney(tx.amount, tx.currency, language)}
                          </span>
                        </td>
                        <td>
                          <span
                            className={`status-pill ${
                              tx.is_voided ? 'voided' : 'active'
                            }`}
                          >
                            {tx.is_voided
                              ? t('transactions.statusVoided')
                              : t('transactions.statusActive')}
                          </span>
                        </td>
                        <td>
                          {!tx.is_voided && (
                            <div className="table-actions">
                              <button
                                type="button"
                                aria-label={t('common.edit')}
                                onClick={() => {
                                  setEditingTx(tx);
                                  setModalOpen(true);
                                }}
                                className="icon-button"
                              >
                                <Pencil size={15} />
                              </button>
                              <button
                                type="button"
                                aria-label={t('transactions.void')}
                                onClick={() => setVoidTarget(tx)}
                                className="icon-button danger"
                              >
                                <Ban size={15} />
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="pagination-bar">
              <span className="muted" style={{ fontSize: '0.875rem' }}>
                {t('transactions.pageInfo', { page, count: totalCount })}
              </span>
              <div className="pagination-actions">
                <button
                  type="button"
                  disabled={!txQuery.data?.previous}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="control-button"
                >
                  {t('transactions.prevPage')}
                </button>
                <button
                  type="button"
                  disabled={!txQuery.data?.next}
                  onClick={() => setPage((p) => p + 1)}
                  className="control-button"
                >
                  {t('transactions.nextPage')}
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      <TransactionModal
        isOpen={modalOpen}
        editingTransaction={editingTx}
        onClose={() => {
          setModalOpen(false);
          setEditingTx(null);
        }}
        onSuccess={(msg) => setFeedback(msg)}
      />

      <VoidConfirmModal
        transaction={voidTarget}
        isPending={voidMutation.isPending}
        onConfirm={() => void handleConfirmVoid()}
        onClose={() => setVoidTarget(null)}
      />
    </div>
  );
}
