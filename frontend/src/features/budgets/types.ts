import type { SupportedCurrency } from '../../shared/types/common';

export type BudgetStatus = 'NORMAL' | 'WARNING' | 'EXCEEDED';

export interface BudgetItem {
  id: string;
  wallet_currency: string;
  currency: SupportedCurrency;
  category: string;
  category_name: string;
  category_system_key: string | null;
  category_icon: string;
  category_color: string;
  month: string;
  period_start: string;
  budget_amount: string;
  spent_amount: string;
  remaining_amount: string;
  percentage_used: string;
  status: BudgetStatus;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BudgetFilters {
  month?: string;
  currency?: SupportedCurrency;
  category?: string;
  is_active?: boolean;
}

export interface CreateBudgetPayload {
  wallet_currency: string;
  category: string;
  amount: string;
  month: string;
}

export interface UpdateBudgetPayload {
  amount?: string;
  is_active?: boolean;
}
