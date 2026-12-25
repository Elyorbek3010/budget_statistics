import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  CreateGoalEntryPayload,
  CreateSavingsGoalPayload,
  SavingsGoalEntryItem,
  SavingsGoalFilters,
  SavingsGoalItem,
  UpdateSavingsGoalPayload,
} from '../types';

export const savingsKeys = {
  all: ['savings-goals'] as const,
  list: (filters?: SavingsGoalFilters) =>
    [...savingsKeys.all, 'list', filters ?? {}] as const,
  detail: (goalId: string) => [...savingsKeys.all, 'detail', goalId] as const,
  entries: (goalId: string) =>
    [...savingsKeys.all, 'entries', goalId] as const,
};

export async function getSavingsGoalsApi(
  filters?: SavingsGoalFilters
): Promise<SavingsGoalItem[]> {
  const params: Record<string, string> = {};
  if (filters?.currency) params.currency = filters.currency;
  if (filters?.status) params.status = filters.status;
  const { data } = await apiClient.get<SavingsGoalItem[]>('/savings-goals/', {
    params,
  });
  return data;
}

export async function getSavingsGoalApi(
  goalId: string
): Promise<SavingsGoalItem> {
  const { data } = await apiClient.get<SavingsGoalItem>(
    `/savings-goals/${goalId}/`
  );
  return data;
}

export async function createSavingsGoalApi(
  payload: CreateSavingsGoalPayload
): Promise<SavingsGoalItem> {
  const { data } = await apiClient.post<SavingsGoalItem>(
    '/savings-goals/',
    payload
  );
  return data;
}

export async function updateSavingsGoalApi(
  goalId: string,
  payload: UpdateSavingsGoalPayload
): Promise<SavingsGoalItem> {
  const { data } = await apiClient.patch<SavingsGoalItem>(
    `/savings-goals/${goalId}/`,
    payload
  );
  return data;
}

export async function archiveSavingsGoalApi(
  goalId: string
): Promise<SavingsGoalItem> {
  const { data } = await apiClient.delete<SavingsGoalItem>(
    `/savings-goals/${goalId}/`
  );
  return data;
}

export async function getGoalEntriesApi(
  goalId: string
): Promise<SavingsGoalEntryItem[]> {
  const { data } = await apiClient.get<SavingsGoalEntryItem[]>(
    `/savings-goals/${goalId}/entries/`
  );
  return data;
}

export async function createGoalEntryApi(
  goalId: string,
  payload: CreateGoalEntryPayload
): Promise<SavingsGoalEntryItem> {
  const { data } = await apiClient.post<SavingsGoalEntryItem>(
    `/savings-goals/${goalId}/entries/`,
    payload
  );
  return data;
}

export async function voidGoalEntryApi(
  goalId: string,
  entryId: string
): Promise<SavingsGoalEntryItem> {
  const { data } = await apiClient.delete<SavingsGoalEntryItem>(
    `/savings-goals/${goalId}/entries/${entryId}/`
  );
  return data;
}

export function useSavingsGoalsQuery(filters?: SavingsGoalFilters) {
  return useQuery({
    queryKey: savingsKeys.list(filters),
    queryFn: () => getSavingsGoalsApi(filters),
  });
}

export function useSavingsGoalQuery(goalId: string) {
  return useQuery({
    queryKey: savingsKeys.detail(goalId),
    queryFn: () => getSavingsGoalApi(goalId),
    enabled: Boolean(goalId),
  });
}

export function useSavingsGoalEntriesQuery(goalId: string) {
  return useQuery({
    queryKey: savingsKeys.entries(goalId),
    queryFn: () => getGoalEntriesApi(goalId),
    enabled: Boolean(goalId),
  });
}

export function useCreateSavingsGoalMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createSavingsGoalApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: savingsKeys.all });
    },
  });
}

export function useUpdateSavingsGoalMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      goalId,
      payload,
    }: {
      goalId: string;
      payload: UpdateSavingsGoalPayload;
    }) => updateSavingsGoalApi(goalId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: savingsKeys.all });
    },
  });
}

export function useArchiveSavingsGoalMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: archiveSavingsGoalApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: savingsKeys.all });
    },
  });
}

export function useCreateGoalEntryMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      goalId,
      payload,
    }: {
      goalId: string;
      payload: CreateGoalEntryPayload;
    }) => createGoalEntryApi(goalId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: savingsKeys.all });
    },
  });
}

export function useVoidGoalEntryMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ goalId, entryId }: { goalId: string; entryId: string }) =>
      voidGoalEntryApi(goalId, entryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: savingsKeys.all });
    },
  });
}
