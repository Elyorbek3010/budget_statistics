import type { SupportedCurrency } from '../../shared/types/common';

export type RecurringTransactionType = 'INCOME' | 'EXPENSE';
export type RecurringIncomeClassification = 'FIXED' | 'VARIABLE' | 'OTHER';
export type RecurringFrequency = 'DAILY' | 'WEEKLY' | 'MONTHLY';
export type RecurringStatus = 'ACTIVE' | 'PAUSED' | 'COMPLETED' | 'CANCELLED';
export type RecurringExecutionStatus = 'SUCCESS' | 'FAILED';

export interface RecurringRule {
  id: string;
  wallet_currency: string;
  currency: SupportedCurrency;
  category: string;
  category_name: string;
  category_system_key: string | null;
  category_icon: string;
  category_color: string;
  transaction_type: RecurringTransactionType;
  income_classification: RecurringIncomeClassification | null;
  amount: string;
  description: string;
  frequency: RecurringFrequency;
  interval: number;
  weekday: number | null;
  day_of_month: number | null;
  start_date: string;
  start_time: string;
  timezone_name: string;
  end_date: string | null;
  next_run_at: string;
  last_run_at: string | null;
  status: RecurringStatus;
  last_error_code: string;
  created_at: string;
  updated_at: string;
}

export interface RecurringExecution {
  id: string;
  recurring_rule: string;
  scheduled_for: string;
  transaction: string | null;
  status: RecurringExecutionStatus;
  error_code: string;
  executed_at: string | null;
  created_at: string;
}

export interface RecurringFilters {
  status?: RecurringStatus | '';
  transaction_type?: RecurringTransactionType | '';
  frequency?: RecurringFrequency | '';
  currency?: SupportedCurrency | '';
}

export interface CreateRecurringRulePayload {
  wallet_currency: string;
  category: string;
  transaction_type: RecurringTransactionType;
  income_classification?: RecurringIncomeClassification | null;
  amount: string;
  description?: string;
  frequency: RecurringFrequency;
  interval: number;
  weekday?: number | null;
  day_of_month?: number | null;
  start_date: string;
  start_time: string;
  timezone_name: string;
  end_date?: string | null;
}

export interface UpdateRecurringRulePayload {
  wallet_currency?: string;
  category?: string;
  income_classification?: RecurringIncomeClassification | null;
  amount?: string;
  description?: string;
  frequency?: RecurringFrequency;
  interval?: number;
  weekday?: number | null;
  day_of_month?: number | null;
  start_date?: string;
  start_time?: string;
  timezone_name?: string;
  end_date?: string | null;
}

export interface ConfirmTemplatePayload {
  amount?: string;
  description?: string;
  transaction_date?: string;
}

export interface TopSpendingCategory {
  category_id: string;
  category_name: string;
  category_system_key: string | null;
  category_icon: string;
  category_color: string;
  total_amount: string;
  percentage: string;
}

export interface MonthlyFinancialSummary {
  month: string;
  currency: SupportedCurrency;
  monthly_salary: string;
  planned_expenses: string;
  actual_expenses: string;
  remaining_planned_allocation: string;
  savings_allocation: string;
  actual_wallet_balance: string;
  top_spending_categories: TopSpendingCategory[];
}
