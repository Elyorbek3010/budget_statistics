import type { SupportedCurrency } from '../../shared/types/common';

export type TransactionType = 'INCOME' | 'EXPENSE';
export type IncomeClassification = 'FIXED' | 'VARIABLE' | 'OTHER';

export interface TransactionItem {
  id: string;
  wallet_currency: string;
  currency: SupportedCurrency;
  category: string;
  category_name: string;
  transaction_type: TransactionType;
  income_classification: IncomeClassification | null;
  amount: string;
  description: string;
  transaction_date: string;
  is_voided: boolean;
  voided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedTransactions {
  count: number;
  next: string | null;
  previous: string | null;
  results: TransactionItem[];
}

export interface TransactionFilters {
  page?: number;
  search?: string;
  transaction_type?: TransactionType;
  category?: string;
  currency?: SupportedCurrency;
  income_classification?: IncomeClassification;
  date_from?: string;
  date_to?: string;
  is_voided?: boolean;
  ordering?: string;
}

export interface CreateTransactionPayload {
  wallet_currency: string;
  category: string;
  transaction_type: TransactionType;
  income_classification?: IncomeClassification | null;
  amount: string;
  description?: string;
  transaction_date: string;
}

export type UpdateTransactionPayload = Partial<CreateTransactionPayload>;
