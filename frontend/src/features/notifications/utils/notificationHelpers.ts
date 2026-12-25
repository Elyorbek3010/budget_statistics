import type { TFunction } from 'i18next';
import { formatMoney } from '../../../shared/utils/formatters';
import type {
  SupportedCurrency,
  SupportedLanguage,
} from '../../../shared/types/common';
import type { NotificationItemData } from '../types';

export function isSafeInternalRoute(url: string): boolean {
  if (!url || typeof url !== 'string') return false;
  const trimmed = url.trim();
  return (
    trimmed.startsWith('/') &&
    !trimmed.startsWith('//') &&
    !trimmed.includes('\\') &&
    !trimmed.includes('\r') &&
    !trimmed.includes('\n')
  );
}

export function buildNotificationParams(
  notification: NotificationItemData,
  t: TFunction,
  language: SupportedLanguage
): Record<string, string> {
  const payload = notification.payload ?? {};
  const currency = (payload.currency || 'UZS') as SupportedCurrency;

  const categoryDisplay = payload.category_system_key
    ? t(`categories.system.${payload.category_system_key}`, {
        defaultValue: payload.category_name || '',
      })
    : payload.category_name || '';

  return {
    ...payload,
    category: categoryDisplay,
    goal: payload.goal_name || '',
    percentage: payload.budget_percentage || payload.progress_percentage || '0',
    milestone: payload.milestone || '',
    amount: payload.amount ? formatMoney(payload.amount, currency, language) : '',
    spent: payload.spent_amount
      ? formatMoney(payload.spent_amount, currency, language)
      : '',
    budget: payload.budget_amount
      ? formatMoney(payload.budget_amount, currency, language)
      : '',
    saved: payload.saved_amount
      ? formatMoney(payload.saved_amount, currency, language)
      : '',
    target: payload.target_amount
      ? formatMoney(payload.target_amount, currency, language)
      : '',
    error: payload.error_code || '',
  };
}
