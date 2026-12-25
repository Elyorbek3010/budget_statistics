import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import { walletKeys } from '../../wallet/api/walletApi';
import type {
  CreateTransactionPayload,
  PaginatedTransactions,
  TransactionFilters,
  TransactionItem,
  UpdateTransactionPayload,
} from '../types';

export const transactionKeys = {
  all: ['transactions'] as const,
  list: (filters?: TransactionFilters) =>
    [...transactionKeys.all, 'list', filters ?? {}] as const,
};

export async function getTransactionsApi(
  filters?: TransactionFilters
): Promise<PaginatedTransactions> {
  const params: Record<string, string | number | boolean> = {};
  if (filters?.page) params.page = filters.page;
  if (filters?.search) params.search = filters.search;
  if (filters?.transaction_type)
    params.transaction_type = filters.transaction_type;
  if (filters?.category) params.category = filters.category;
  if (filters?.currency) params.currency = filters.currency;
  if (filters?.income_classification)
    params.income_classification = filters.income_classification;
  if (filters?.date_from) params.date_from = filters.date_from;
  if (filters?.date_to) params.date_to = filters.date_to;
  if (typeof filters?.is_voided === 'boolean')
    params.is_voided = filters.is_voided;
  if (filters?.ordering) params.ordering = filters.ordering;

  const { data } = await apiClient.get<PaginatedTransactions>('/transactions/', {
    params,
  });
  return data;
}

export async function createTransactionApi(
  payload: CreateTransactionPayload
): Promise<TransactionItem> {
  const { data } = await apiClient.post<TransactionItem>(
    '/transactions/',
    payload
  );
  return data;
}

export async function updateTransactionApi(
  transactionId: string,
  payload: UpdateTransactionPayload
): Promise<TransactionItem> {
  const { data } = await apiClient.patch<TransactionItem>(
    `/transactions/${transactionId}/`,
    payload
  );
  return data;
}

export async function voidTransactionApi(
  transactionId: string
): Promise<TransactionItem> {
  const { data } = await apiClient.delete<TransactionItem>(
    `/transactions/${transactionId}/`
  );
  return data;
}

export function useTransactionsQuery(filters?: TransactionFilters) {
  return useQuery({
    queryKey: transactionKeys.list(filters),
    queryFn: () => getTransactionsApi(filters),
  });
}

export function useCreateTransactionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createTransactionApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transactionKeys.all });
      void queryClient.invalidateQueries({ queryKey: walletKeys.detail() });
    },
  });
}

export function useUpdateTransactionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      transactionId,
      payload,
    }: {
      transactionId: string;
      payload: UpdateTransactionPayload;
    }) => updateTransactionApi(transactionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transactionKeys.all });
      void queryClient.invalidateQueries({ queryKey: walletKeys.detail() });
    },
  });
}

export function useVoidTransactionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: voidTransactionApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transactionKeys.all });
      void queryClient.invalidateQueries({ queryKey: walletKeys.detail() });
    },
  });
}
