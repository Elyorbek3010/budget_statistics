import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  BudgetFilters,
  BudgetItem,
  CreateBudgetPayload,
  UpdateBudgetPayload,
} from '../types';

export const budgetKeys = {
  all: ['budgets'] as const,
  list: (filters?: BudgetFilters) =>
    [...budgetKeys.all, 'list', filters ?? {}] as const,
};

export async function getBudgetsApi(
  filters?: BudgetFilters
): Promise<BudgetItem[]> {
  const params: Record<string, string | boolean> = {};
  if (filters?.month) params.month = filters.month;
  if (filters?.currency) params.currency = filters.currency;
  if (filters?.category) params.category = filters.category;
  if (typeof filters?.is_active === 'boolean')
    params.is_active = filters.is_active;

  const { data } = await apiClient.get<BudgetItem[]>('/budgets/', { params });
  return data;
}

export async function createBudgetApi(
  payload: CreateBudgetPayload
): Promise<BudgetItem> {
  const { data } = await apiClient.post<BudgetItem>('/budgets/', payload);
  return data;
}

export async function updateBudgetApi(
  budgetId: string,
  payload: UpdateBudgetPayload
): Promise<BudgetItem> {
  const { data } = await apiClient.patch<BudgetItem>(
    `/budgets/${budgetId}/`,
    payload
  );
  return data;
}

export async function deactivateBudgetApi(
  budgetId: string
): Promise<BudgetItem> {
  const { data } = await apiClient.delete<BudgetItem>(`/budgets/${budgetId}/`);
  return data;
}

export function useBudgetsQuery(filters?: BudgetFilters) {
  return useQuery({
    queryKey: budgetKeys.list(filters),
    queryFn: () => getBudgetsApi(filters),
  });
}

export function useCreateBudgetMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createBudgetApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: budgetKeys.all });
    },
  });
}

export function useUpdateBudgetMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      budgetId,
      payload,
    }: {
      budgetId: string;
      payload: UpdateBudgetPayload;
    }) => updateBudgetApi(budgetId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: budgetKeys.all });
    },
  });
}

export function useDeactivateBudgetMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deactivateBudgetApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: budgetKeys.all });
    },
  });
}
