import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { AlertTriangle, Loader2, X } from 'lucide-react';
import type { TransactionItem } from '../types';

interface VoidConfirmModalProps {
  transaction: TransactionItem | null;
  isPending: boolean;
  onConfirm: () => void;
  onClose: () => void;
}

export function VoidConfirmModal({
  transaction,
  isPending,
  onConfirm,
  onClose,
}: VoidConfirmModalProps) {
  const { t } = useTranslation();

  useEffect(() => {
    if (!transaction) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [transaction, onClose]);

  if (!transaction) return null;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="void-modal-title"
    >
      <div className="modal-card modal-card-sm">
        <div className="modal-header">
          <div className="modal-title-with-icon">
            <AlertTriangle size={20} className="text-danger" />
            <h2 id="void-modal-title">{t('transactions.voidConfirmTitle')}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="icon-button"
          >
            <X size={18} />
          </button>
        </div>

        <p className="muted" style={{ marginTop: 0 }}>
          {t('transactions.voidConfirmMessage', {
            amount: transaction.amount,
            currency: transaction.currency,
          })}
        </p>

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
            type="button"
            onClick={onConfirm}
            disabled={isPending}
            className="danger-button"
          >
            {isPending ? (
              <Loader2 className="spin" size={16} />
            ) : (
              t('transactions.voidConfirmButton')
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
