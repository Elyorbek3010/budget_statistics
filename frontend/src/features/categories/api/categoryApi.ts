import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  CategoryFilters,
  CategoryItem,
  CreateCategoryPayload,
} from '../types';

export const categoryKeys = {
  all: ['categories'] as const,
  list: (filters?: CategoryFilters) =>
    [...categoryKeys.all, 'list', filters ?? {}] as const,
};

export async function getCategoriesApi(
  filters?: CategoryFilters
): Promise<CategoryItem[]> {
  const params: Record<string, string | boolean> = {};
  if (filters?.category_type) {
    params.category_type = filters.category_type;
  }
  if (typeof filters?.is_active === 'boolean') {
    params.is_active = filters.is_active;
  }
  const { data } = await apiClient.get<CategoryItem[]>('/categories/', {
    params,
  });
  return data;
}

export async function createCategoryApi(
  payload: CreateCategoryPayload
): Promise<CategoryItem> {
  const { data } = await apiClient.post<CategoryItem>('/categories/', payload);
  return data;
}

export async function deactivateCategoryApi(
  categoryId: string
): Promise<CategoryItem> {
  const { data } = await apiClient.delete<CategoryItem>(
    `/categories/${categoryId}/`
  );
  return data;
}

export function useCategoriesQuery(filters?: CategoryFilters) {
  return useQuery({
    queryKey: categoryKeys.list(filters),
    queryFn: () => getCategoriesApi(filters),
  });
}

export function useCreateCategoryMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createCategoryApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: categoryKeys.all });
    },
  });
}

export function useDeactivateCategoryMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deactivateCategoryApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: categoryKeys.all });
    },
  });
}
