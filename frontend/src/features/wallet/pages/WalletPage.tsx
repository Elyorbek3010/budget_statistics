import { useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Lock, Pencil, Plus } from 'lucide-react';
import { parseApiError } from '../../auth/api/authApi';
import type { SupportedCurrency } from '../../../shared/types/common';
import {
  formatMoney,
  isValidNonNegativeDecimal,
} from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import {
  useAddWalletCurrencyMutation,
  useUpdateWalletCurrencyMutation,
  useUpdateWalletNameMutation,
  useWalletQuery,
} from '../api/walletApi';
import type { WalletCurrencyItem } from '../types';

const ALL_CURRENCIES: SupportedCurrency[] = ['UZS', 'USD', 'EUR', 'RUB'];

export function WalletPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);

  const walletQuery = useWalletQuery();
  const renameMutation = useUpdateWalletNameMutation();
  const addCurrencyMutation = useAddWalletCurrencyMutation();
  const updateCurrencyMutation = useUpdateWalletCurrencyMutation();

  const [walletName, setWalletName] = useState('');
  const [newCurrency, setNewCurrency] = useState<SupportedCurrency>('USD');
  const [newOpeningBalance, setNewOpeningBalance] = useState('0');
  const [editingBalanceId, setEditingBalanceId] = useState<string | null>(null);
  const [editingBalanceValue, setEditingBalanceValue] = useState('');
  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  useEffect(() => {
    if (walletQuery.data) {
      setWalletName(walletQuery.data.name);
      const existing = new Set(
        walletQuery.data.currencies.map((c) => c.currency)
      );
      const nextAvailable = ALL_CURRENCIES.find((c) => !existing.has(c));
      if (nextAvailable) setNewCurrency(nextAvailable);
    }
  }, [walletQuery.data]);

  const existingCodes = new Set(
    walletQuery.data?.currencies.map((c) => c.currency) ?? []
  );
  const availableToAdd = ALL_CURRENCIES.filter((c) => !existingCodes.has(c));

  const handleRenameSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!walletName.trim()) return;
    try {
      await renameMutation.mutateAsync(walletName.trim());
      setFeedback({ type: 'success', text: t('wallet.nameUpdated') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleAddCurrency = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!isValidNonNegativeDecimal(newOpeningBalance)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await addCurrencyMutation.mutateAsync({
        currency: newCurrency,
        opening_balance: newOpeningBalance.trim(),
      });
      setNewOpeningBalance('0');
      setFeedback({ type: 'success', text: t('wallet.currencyAdded') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleToggleActive = async (wc: WalletCurrencyItem) => {
    setFeedback(null);
    try {
      await updateCurrencyMutation.mutateAsync({
        currencyId: wc.id,
        payload: { is_active: !wc.is_active },
      });
      setFeedback({ type: 'success', text: t('wallet.currencyUpdated') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleSaveOpeningBalance = async (currencyId: string) => {
    setFeedback(null);
    if (!isValidNonNegativeDecimal(editingBalanceValue)) {
      setFeedback({
        type: 'error',
        text: t('transactions.errors.amountPositive'),
      });
      return;
    }
    try {
      await updateCurrencyMutation.mutateAsync({
        currencyId,
        payload: { opening_balance: editingBalanceValue.trim() },
      });
      setEditingBalanceId(null);
      setFeedback({ type: 'success', text: t('wallet.currencyUpdated') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('wallet.title')}</h1>
        <p className="muted page-subtitle">{t('wallet.subtitle')}</p>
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

      {walletQuery.isLoading ? (
        <div className="card">
          <p className="muted">{t('common.loading')}</p>
        </div>
      ) : walletQuery.isError ? (
        <div className="alert-error" role="alert">
          {t('wallet.loadError')}
        </div>
      ) : (
        <>
          <section className="card">
            <form onSubmit={handleRenameSubmit} className="inline-form">
              <div className="form-group" style={{ flex: 1 }}>
                <label htmlFor="wallet-name-input">
                  {t('wallet.walletName')}
                </label>
                <input
                  id="wallet-name-input"
                  type="text"
                  value={walletName}
                  onChange={(e) => setWalletName(e.target.value)}
                  className="form-input"
                  required
                />
              </div>
              <button
                type="submit"
                disabled={renameMutation.isPending}
                className="primary-button btn-inline"
              >
                {renameMutation.isPending
                  ? t('common.saving')
                  : t('wallet.renameWallet')}
              </button>
            </form>
          </section>

          <section className="card">
            <h2 style={{ marginTop: 0 }}>{t('wallet.currenciesTitle')}</h2>
            <div className="currency-grid">
              {walletQuery.data?.currencies.map((wc) => (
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
                  <div className="muted" style={{ fontSize: '0.85rem' }}>
                    {t('wallet.openingBalance')}:{' '}
                    <strong>
                      {formatMoney(wc.opening_balance, wc.currency, language)}
                    </strong>
                  </div>

                  {wc.opening_balance_editable ? (
                    editingBalanceId === wc.id ? (
                      <div className="inline-edit-row">
                        <input
                          type="text"
                          inputMode="decimal"
                          aria-label={t('wallet.editOpeningBalance')}
                          value={editingBalanceValue}
                          onChange={(e) =>
                            setEditingBalanceValue(e.target.value)
                          }
                          className="form-input"
                        />
                        <button
                          type="button"
                          onClick={() => void handleSaveOpeningBalance(wc.id)}
                          disabled={updateCurrencyMutation.isPending}
                          className="primary-button btn-inline"
                        >
                          {t('common.save')}
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingBalanceId(null)}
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
                            setEditingBalanceId(wc.id);
                            setEditingBalanceValue(wc.opening_balance);
                          }}
                          className="control-button"
                        >
                          <Pencil size={14} />
                          <span>{t('wallet.editOpeningBalance')}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleToggleActive(wc)}
                          disabled={updateCurrencyMutation.isPending}
                          className="control-button"
                        >
                          {wc.is_active
                            ? t('wallet.deactivate')
                            : t('wallet.activate')}
                        </button>
                      </div>
                    )
                  ) : (
                    <div className="card-actions-column">
                      <div className="locked-hint">
                        <Lock size={14} />
                        <span>{t('wallet.openingBalanceLocked')}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => void handleToggleActive(wc)}
                        disabled={updateCurrencyMutation.isPending}
                        className="control-button"
                        style={{ alignSelf: 'flex-start' }}
                      >
                        {wc.is_active
                          ? t('wallet.deactivate')
                          : t('wallet.activate')}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>

          <section className="card">
            <h2 style={{ marginTop: 0 }}>{t('wallet.addCurrencyTitle')}</h2>
            {availableToAdd.length === 0 ? (
              <p className="muted" style={{ marginBottom: 0 }}>
                {t('wallet.allCurrenciesAdded')}
              </p>
            ) : (
              <form onSubmit={handleAddCurrency} className="inline-form">
                <div className="form-group">
                  <label htmlFor="add-currency-code">
                    {t('wallet.currencyCode')}
                  </label>
                  <select
                    id="add-currency-code"
                    value={newCurrency}
                    onChange={(e) =>
                      setNewCurrency(e.target.value as SupportedCurrency)
                    }
                    className="form-input"
                  >
                    {availableToAdd.map((code) => (
                      <option key={code} value={code}>
                        {code}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label htmlFor="add-opening-balance">
                    {t('wallet.openingBalance')}
                  </label>
                  <input
                    id="add-opening-balance"
                    type="text"
                    inputMode="decimal"
                    value={newOpeningBalance}
                    onChange={(e) => setNewOpeningBalance(e.target.value)}
                    className="form-input"
                  />
                </div>

                <button
                  type="submit"
                  disabled={addCurrencyMutation.isPending}
                  className="primary-button btn-inline"
                >
                  <Plus size={16} />
                  <span>{t('wallet.addCurrencyButton')}</span>
                </button>
              </form>
            )}
          </section>
        </>
      )}
    </div>
  );
}
