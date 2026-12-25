import type { SupportedCurrency } from '../../shared/types/common';

export type SavingsGoalStatus = 'ACTIVE' | 'COMPLETED' | 'ARCHIVED';
export type SavingsEntryType = 'CONTRIBUTION' | 'WITHDRAWAL';

export interface SavingsGoalItem {
  id: string;
  wallet_currency: string;
  currency: SupportedCurrency;
  name: string;
  description: string;
  target_amount: string;
  saved_amount: string;
  remaining_amount: string;
  progress_percentage: string;
  target_date: string | null;
  is_archived: boolean;
  status: SavingsGoalStatus;
  created_at: string;
  updated_at: string;
}

export interface SavingsGoalEntryItem {
  id: string;
  savings_goal: string;
  entry_type: SavingsEntryType;
  amount: string;
  entry_date: string;
  description: string;
  is_voided: boolean;
  voided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SavingsGoalFilters {
  currency?: SupportedCurrency;
  status?: SavingsGoalStatus;
}

export interface CreateSavingsGoalPayload {
  wallet_currency: string;
  name: string;
  description?: string;
  target_amount: string;
  target_date?: string | null;
}

export interface UpdateSavingsGoalPayload {
  name?: string;
  description?: string;
  target_amount?: string;
  target_date?: string | null;
  is_archived?: boolean;
}

export interface CreateGoalEntryPayload {
  entry_type: SavingsEntryType;
  amount: string;
  entry_date: string;
  description?: string;
}
