import type { SupportedCurrency } from '../../shared/types/common';

export interface WalletCurrencyItem {
  id: string;
  currency: SupportedCurrency;
  opening_balance: string;
  current_balance: string;
  opening_balance_editable: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface WalletData {
  id: string;
  name: string;
  currencies: WalletCurrencyItem[];
  created_at: string;
  updated_at: string;
}

export interface AddWalletCurrencyPayload {
  currency: SupportedCurrency;
  opening_balance?: string;
}

export interface UpdateWalletCurrencyPayload {
  opening_balance?: string;
  is_active?: boolean;
}
