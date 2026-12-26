import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  ConfirmTemplatePayload,
  CreateRecurringRulePayload,
  MonthlyFinancialSummary,
  RecurringExecution,
  RecurringFilters,
  RecurringRule,
  UpdateRecurringRulePayload,
} from '../types';

export const recurringKeys = {
  all: ['recurring'] as const,
  list: (filters?: RecurringFilters) =>
    [...recurringKeys.all, 'list', filters ?? {}] as const,
  executions: (ruleId: string) =>
    [...recurringKeys.all, 'executions', ruleId] as const,
};

interface PaginatedResponse<T> {
  count?: number;
  results?: T[];
}

function unwrapList<T>(payload: T[] | PaginatedResponse<T>): T[] {
  if (Array.isArray(payload)) {
    return payload;
  }
  return payload.results ?? [];
}

export async function getRecurringRulesApi(
  filters?: RecurringFilters
): Promise<RecurringRule[]> {
  const params: Record<string, string> = {};
  if (filters?.status) params.status = filters.status;
  if (filters?.transaction_type)
    params.transaction_type = filters.transaction_type;
  if (filters?.frequency) params.frequency = filters.frequency;
  if (filters?.currency) params.currency = filters.currency;

  const { data } = await apiClient.get<
    RecurringRule[] | PaginatedResponse<RecurringRule>
  >('/recurring/', { params });
  return unwrapList(data);
}

export async function createRecurringRuleApi(
  payload: CreateRecurringRulePayload
): Promise<RecurringRule> {
  const { data } = await apiClient.post<RecurringRule>('/recurring/', payload);
  return data;
}

export async function updateRecurringRuleApi(
  ruleId: string,
  payload: UpdateRecurringRulePayload
): Promise<RecurringRule> {
  const { data } = await apiClient.patch<RecurringRule>(
    `/recurring/${ruleId}/`,
    payload
  );
  return data;
}

export async function pauseRecurringRuleApi(
  ruleId: string
): Promise<RecurringRule> {
  const { data } = await apiClient.post<RecurringRule>(
    `/recurring/${ruleId}/pause/`
  );
  return data;
}

export async function resumeRecurringRuleApi(
  ruleId: string
): Promise<RecurringRule> {
  const { data } = await apiClient.post<RecurringRule>(
    `/recurring/${ruleId}/resume/`
  );
  return data;
}

export async function cancelRecurringRuleApi(
  ruleId: string
): Promise<RecurringRule> {
  const { data } = await apiClient.post<RecurringRule>(
    `/recurring/${ruleId}/cancel/`
  );
  return data;
}

export async function getRecurringExecutionsApi(
  ruleId: string
): Promise<RecurringExecution[]> {
  const { data } = await apiClient.get<
    RecurringExecution[] | PaginatedResponse<RecurringExecution>
  >(`/recurring/${ruleId}/executions/`);
  return unwrapList(data);
}

export function useRecurringRulesQuery(filters?: RecurringFilters) {
  return useQuery({
    queryKey: recurringKeys.list(filters),
    queryFn: () => getRecurringRulesApi(filters),
  });
}

export function useRecurringExecutionsQuery(ruleId: string | null) {
  return useQuery({
    queryKey: recurringKeys.executions(ruleId ?? ''),
    queryFn: () => getRecurringExecutionsApi(ruleId!),
    enabled: Boolean(ruleId),
  });
}

export function useCreateRecurringRuleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createRecurringRuleApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
    },
  });
}

export function useUpdateRecurringRuleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      ruleId,
      payload,
    }: {
      ruleId: string;
      payload: UpdateRecurringRulePayload;
    }) => updateRecurringRuleApi(ruleId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
    },
  });
}

export function usePauseRecurringRuleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: pauseRecurringRuleApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
    },
  });
}

export function useResumeRecurringRuleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: resumeRecurringRuleApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
    },
  });
}

export function useCancelRecurringRuleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: cancelRecurringRuleApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
    },
  });
}

export async function confirmTemplateApi(
  ruleId: string,
  payload: ConfirmTemplatePayload
) {
  const { data } = await apiClient.post(
    `/recurring/${ruleId}/confirm/`,
    payload
  );
  return data;
}

export async function getMonthlySummaryApi(
  month: string,
  currency: string
): Promise<MonthlyFinancialSummary> {
  const { data } = await apiClient.get<MonthlyFinancialSummary>(
    '/recurring/monthly-summary/',
    { params: { month, currency } }
  );
  return data;
}

export function useConfirmTemplateMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      ruleId,
      payload,
    }: {
      ruleId: string;
      payload: ConfirmTemplatePayload;
    }) => confirmTemplateApi(ruleId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: recurringKeys.all });
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['wallet'] });
      void queryClient.invalidateQueries({ queryKey: ['budgets'] });
      void queryClient.invalidateQueries({ queryKey: ['analytics'] });
      void queryClient.invalidateQueries({ queryKey: ['notifications'] });
    },
  });
}

export function useMonthlySummaryQuery(month: string, currency: string) {
  return useQuery({
    queryKey: [...recurringKeys.all, 'monthly-summary', month, currency] as const,
    queryFn: () => getMonthlySummaryApi(month, currency),
    enabled: Boolean(month && currency),
  });
}
