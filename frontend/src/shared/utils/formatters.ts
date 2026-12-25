import type { SupportedCurrency, SupportedLanguage } from '../types/common';

const LOCALE_MAP: Record<SupportedLanguage, string> = {
  uz: 'uz-UZ',
  ru: 'ru-RU',
  en: 'en-US',
};

const POSITIVE_DECIMAL_PATTERN = /^\d+(\.\d{1,4})?$/;

export function formatMoney(
  amount: string | number,
  currency: SupportedCurrency,
  language: SupportedLanguage
): string {
  const numeric = typeof amount === 'string' ? Number(amount) : amount;
  if (!Number.isFinite(numeric)) {
    return `0 ${currency}`;
  }

  const maxFractionDigits = currency === 'UZS' ? 0 : 2;
  const formatted = new Intl.NumberFormat(LOCALE_MAP[language], {
    minimumFractionDigits: 0,
    maximumFractionDigits: maxFractionDigits,
  }).format(numeric);

  return `${formatted} ${currency}`;
}

export function formatDateTime(
  isoString: string,
  language: SupportedLanguage
): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return new Intl.DateTimeFormat(LOCALE_MAP[language], {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function toDateTimeLocalValue(isoString?: string): string {
  const date = isoString ? new Date(isoString) : new Date();
  if (Number.isNaN(date.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function isValidPositiveDecimal(value: string): boolean {
  const trimmed = value.trim();
  if (!POSITIVE_DECIMAL_PATTERN.test(trimmed)) return false;
  return Number(trimmed) > 0;
}

export function isValidNonNegativeDecimal(value: string): boolean {
  return POSITIVE_DECIMAL_PATTERN.test(value.trim());
}

export function getCurrentMonthStartIso(): string {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1, 0, 0, 0, 0);
  return start.toISOString();
}
