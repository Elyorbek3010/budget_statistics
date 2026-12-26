import type { SupportedCurrency } from '../../shared/types/common';
import type { CategoryType } from '../categories/types';

export type AnalyticsPeriod = 'daily' | 'weekly' | 'monthly' | 'yearly';
export type AnalyticsInterval = 'daily' | 'weekly' | 'monthly';

export interface AnalyticsQueryParams {
  currency: SupportedCurrency;
  period: AnalyticsPeriod;
  interval?: AnalyticsInterval;
  category_type?: CategoryType;
  date_from?: string;
  date_to?: string;
  tz?: string;
}

export interface AnalyticsOverview {
  currency: SupportedCurrency;
  period_start: string;
  period_end: string;
  total_income: string;
  total_expenses: string;
  net_cash_flow: string;
  transaction_count: number;
  income_transaction_count: number;
  expense_transaction_count: number;
  savings_rate: string;
}

export interface TrendPoint {
  period_label: string;
  date: string;
  income: string;
  expenses: string;
  net_cash_flow: string;
}

export interface AnalyticsTrends {
  currency: SupportedCurrency;
  interval: AnalyticsInterval;
  period_start: string;
  period_end: string;
  points: TrendPoint[];
}

export interface CategoryBreakdownItem {
  category_id: string;
  category_name: string;
  system_key: string | null;
  icon: string;
  color: string;
  total_amount: string;
  transaction_count: number;
  percentage: string;
}

export interface AnalyticsCategories {
  currency: SupportedCurrency;
  category_type: CategoryType;
  period_start: string;
  period_end: string;
  total_amount: string;
  categories: CategoryBreakdownItem[];
}

export interface AnalyticsComparison {
  currency: SupportedCurrency;
  current_period_start: string;
  current_period_end: string;
  previous_period_start: string;
  previous_period_end: string;
  current_income: string;
  previous_income: string;
  current_expenses: string;
  previous_expenses: string;
  income_percentage_change: string | null;
  expense_percentage_change: string | null;
  current_net_cash_flow: string;
  previous_net_cash_flow: string;
}
