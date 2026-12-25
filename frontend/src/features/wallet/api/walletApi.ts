import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  AddWalletCurrencyPayload,
  UpdateWalletCurrencyPayload,
  WalletCurrencyItem,
  WalletData,
} from '../types';

export const walletKeys = {
  all: ['wallet'] as const,
  detail: () => [...walletKeys.all, 'detail'] as const,
};

export async function getWalletApi(): Promise<WalletData> {
  const { data } = await apiClient.get<WalletData>('/wallet/');
  return data;
}

export async function updateWalletNameApi(name: string): Promise<WalletData> {
  const { data } = await apiClient.patch<WalletData>('/wallet/', { name });
  return data;
}

export async function addWalletCurrencyApi(
  payload: AddWalletCurrencyPayload
): Promise<WalletCurrencyItem> {
  const { data } = await apiClient.post<WalletCurrencyItem>(
    '/wallet/currencies/',
    payload
  );
  return data;
}

export async function updateWalletCurrencyApi(
  currencyId: string,
  payload: UpdateWalletCurrencyPayload
): Promise<WalletCurrencyItem> {
  const { data } = await apiClient.patch<WalletCurrencyItem>(
    `/wallet/currencies/${currencyId}/`,
    payload
  );
  return data;
}

export function useWalletQuery() {
  return useQuery({
    queryKey: walletKeys.detail(),
    queryFn: getWalletApi,
  });
}

export function useUpdateWalletNameMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: updateWalletNameApi,
    onSuccess: (updated) => {
      queryClient.setQueryData(walletKeys.detail(), updated);
    },
  });
}

export function useAddWalletCurrencyMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: addWalletCurrencyApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: walletKeys.detail() });
    },
  });
}

export function useUpdateWalletCurrencyMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      currencyId,
      payload,
    }: {
      currencyId: string;
      payload: UpdateWalletCurrencyPayload;
    }) => updateWalletCurrencyApi(currencyId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: walletKeys.detail() });
    },
  });
}
