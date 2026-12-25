import { useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Loader2, X } from 'lucide-react';
import { parseApiError } from '../../auth/api/authApi';
import { useCategoriesQuery } from '../../categories/api/categoryApi';
import { getCategoryDisplayName } from '../../categories/utils/categoryHelpers';
import { useWalletQuery } from '../../wallet/api/walletApi';
import {
  isValidPositiveDecimal,
  toDateTimeLocalValue,
} from '../../../shared/utils/formatters';
import {
  useCreateTransactionMutation,
  useUpdateTransactionMutation,
} from '../api/transactionApi';
import type {
  IncomeClassification,
  TransactionItem,
  TransactionType,
} from '../types';

interface TransactionModalProps {
  isOpen: boolean;
  initialType?: TransactionType;
  editingTransaction?: TransactionItem | null;
  onClose: () => void;
  onSuccess?: (message: string) => void;
}

export function TransactionModal({
  isOpen,
  initialType = 'EXPENSE',
  editingTransaction = null,
  onClose,
  onSuccess,
}: TransactionModalProps) {
  const { t } = useTranslation();
  const isEditing = Boolean(editingTransaction);

  const { data: wallet } = useWalletQuery();
  const { data: categories = [] } = useCategoriesQuery({ is_active: true });
  const createMutation = useCreateTransactionMutation();
  const updateMutation = useUpdateTransactionMutation();

  const [transactionType, setTransactionType] =
    useState<TransactionType>(initialType);
  const [walletCurrencyId, setWalletCurrencyId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [incomeClassification, setIncomeClassification] =
    useState<IncomeClassification>('FIXED');
  const [amount, setAmount] = useState('');
  const [transactionDate, setTransactionDate] = useState('');
  const [description, setDescription] = useState('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrorMessage(null);
    if (editingTransaction) {
      setTransactionType(editingTransaction.transaction_type);
      setWalletCurrencyId(editingTransaction.wallet_currency);
      setCategoryId(editingTransaction.category);
      setIncomeClassification(
        editingTransaction.income_classification ?? 'FIXED'
      );
      setAmount(editingTransaction.amount);
      setTransactionDate(
        toDateTimeLocalValue(editingTransaction.transaction_date)
      );
      setDescription(editingTransaction.description);
    } else {
      setTransactionType(initialType);
      const activeCurrency =
        wallet?.currencies.find((c) => c.is_active) ?? wallet?.currencies[0];
      setWalletCurrencyId(activeCurrency?.id ?? '');
      setCategoryId('');
      setIncomeClassification('FIXED');
      setAmount('');
      setTransactionDate(toDateTimeLocalValue());
      setDescription('');
    }
  }, [isOpen, editingTransaction, initialType, wallet]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const matchingCategories = categories.filter(
    (c) => c.category_type === transactionType
  );
  const availableCurrencies = (wallet?.currencies ?? []).filter(
    (c) => c.is_active || c.id === editingTransaction?.wallet_currency
  );

  const isPending = createMutation.isPending || updateMutation.isPending;

  const handleTypeChange = (nextType: TransactionType) => {
    setTransactionType(nextType);
    const currentCategory = categories.find((c) => c.id === categoryId);
    if (currentCategory && currentCategory.category_type !== nextType) {
      setCategoryId('');
    }
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!walletCurrencyId) {
      setErrorMessage(t('transactions.errors.walletCurrencyRequired'));
      return;
    }
    if (!categoryId) {
      setErrorMessage(t('transactions.errors.categoryRequired'));
      return;
    }
    if (!isValidPositiveDecimal(amount)) {
      setErrorMessage(t('transactions.errors.amountPositive'));
      return;
    }
    if (!transactionDate) {
      setErrorMessage(t('transactions.errors.dateRequired'));
      return;
    }

    const isoDate = new Date(transactionDate).toISOString();
    const payload = {
      wallet_currency: walletCurrencyId,
      category: categoryId,
      transaction_type: transactionType,
      income_classification:
        transactionType === 'INCOME' ? incomeClassification : null,
      amount: amount.trim(),
      description: description.trim(),
      transaction_date: isoDate,
    };

    try {
      if (isEditing && editingTransaction) {
        await updateMutation.mutateAsync({
          transactionId: editingTransaction.id,
          payload,
        });
        onSuccess?.(t('transactions.updatedSuccess'));
      } else {
        await createMutation.mutateAsync(payload);
        onSuccess?.(t('transactions.createdSuccess'));
      }
      onClose();
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setErrorMessage(parsed.message);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tx-modal-title"
    >
      <div className="modal-card">
        <div className="modal-header">
          <h2 id="tx-modal-title">
            {isEditing
              ? t('transactions.editTransaction')
              : t('transactions.addTransaction')}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="icon-button"
          >
            <X size={18} />
          </button>
        </div>

        {errorMessage && (
          <div className="alert-error" role="alert">
            {errorMessage}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="auth-form">
          <div className="type-toggle-group" role="group" aria-label={t('transactions.type')}>
            <button
              type="button"
              className={`type-toggle-btn ${
                transactionType === 'INCOME' ? 'active income' : ''
              }`}
              onClick={() => handleTypeChange('INCOME')}
            >
              {t('transactions.income')}
            </button>
            <button
              type="button"
              className={`type-toggle-btn ${
                transactionType === 'EXPENSE' ? 'active expense' : ''
              }`}
              onClick={() => handleTypeChange('EXPENSE')}
            >
              {t('transactions.expense')}
            </button>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label htmlFor="tx-amount">{t('transactions.amount')}</label>
              <input
                id="tx-amount"
                type="text"
                inputMode="decimal"
                placeholder="0.00"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="tx-currency">{t('transactions.currency')}</label>
              <select
                id="tx-currency"
                value={walletCurrencyId}
                onChange={(e) => setWalletCurrencyId(e.target.value)}
                className="form-input"
                required
              >
                {availableCurrencies.map((wc) => (
                  <option key={wc.id} value={wc.id}>
                    {wc.currency}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="tx-category">{t('transactions.category')}</label>
            <select
              id="tx-category"
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="form-input"
              required
            >
              <option value="">{t('transactions.selectCategory')}</option>
              {matchingCategories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {getCategoryDisplayName(cat, t)}
                </option>
              ))}
            </select>
          </div>

          {transactionType === 'INCOME' && (
            <div className="form-group">
              <label htmlFor="tx-classification">
                {t('transactions.classification')}
              </label>
              <select
                id="tx-classification"
                value={incomeClassification}
                onChange={(e) =>
                  setIncomeClassification(e.target.value as IncomeClassification)
                }
                className="form-input"
              >
                <option value="FIXED">
                  {t('transactions.classificationFixed')}
                </option>
                <option value="VARIABLE">
                  {t('transactions.classificationVariable')}
                </option>
                <option value="OTHER">
                  {t('transactions.classificationOther')}
                </option>
              </select>
            </div>
          )}

          <div className="form-group">
            <label htmlFor="tx-date">{t('transactions.date')}</label>
            <input
              id="tx-date"
              type="datetime-local"
              value={transactionDate}
              onChange={(e) => setTransactionDate(e.target.value)}
              className="form-input"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="tx-description">
              {t('transactions.description')}
            </label>
            <textarea
              id="tx-description"
              rows={2}
              maxLength={500}
              placeholder={t('transactions.descriptionPlaceholder')}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="modal-actions">
            <button
              type="button"
              onClick={onClose}
              className="control-button"
              disabled={isPending}
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isPending}
              className="primary-button"
              style={{ width: 'auto', marginTop: 0 }}
            >
              {isPending ? (
                <>
                  <Loader2 className="spin" size={16} />
                  <span>{t('common.saving')}</span>
                </>
              ) : (
                t('common.save')
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
