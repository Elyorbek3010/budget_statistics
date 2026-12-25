import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import { useAuthStore } from '../../../store/useAuthStore';
import type {
  NotificationFilters,
  NotificationItemData,
  PaginatedNotifications,
} from '../types';

export const notificationKeys = {
  all: ['notifications'] as const,
  unreadCount: () => [...notificationKeys.all, 'unread-count'] as const,
  list: (filters?: NotificationFilters) =>
    [...notificationKeys.all, 'list', filters ?? {}] as const,
};

function normalizePaginated(
  data: PaginatedNotifications | NotificationItemData[]
): PaginatedNotifications {
  if (Array.isArray(data)) {
    return {
      count: data.length,
      next: null,
      previous: null,
      results: data,
    };
  }
  return data;
}

export async function getNotificationsApi(
  filters?: NotificationFilters
): Promise<PaginatedNotifications> {
  const params: Record<string, string | number | boolean> = {};
  if (typeof filters?.is_read === 'boolean') params.is_read = filters.is_read;
  if (typeof filters?.include_dismissed === 'boolean') {
    params.include_dismissed = filters.include_dismissed;
  }
  if (typeof filters?.page === 'number') params.page = filters.page;

  const { data } = await apiClient.get<
    PaginatedNotifications | NotificationItemData[]
  >('/notifications/', { params });
  return normalizePaginated(data);
}

export async function getUnreadNotificationCountApi(): Promise<number> {
  const { data } = await apiClient.get<{ unread_count: number }>(
    '/notifications/unread-count/'
  );
  return data.unread_count ?? 0;
}

export async function markNotificationReadApi(
  notificationId: string
): Promise<NotificationItemData> {
  const { data } = await apiClient.post<NotificationItemData>(
    `/notifications/${notificationId}/read/`
  );
  return data;
}

export async function markAllNotificationsReadApi(): Promise<{
  updated_count: number;
}> {
  const { data } = await apiClient.post<{ updated_count: number }>(
    '/notifications/read-all/'
  );
  return data;
}

export async function dismissNotificationApi(
  notificationId: string
): Promise<NotificationItemData> {
  const { data } = await apiClient.post<NotificationItemData>(
    `/notifications/${notificationId}/dismiss/`
  );
  return data;
}

export function useUnreadNotificationCountQuery() {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  return useQuery({
    queryKey: notificationKeys.unreadCount(),
    queryFn: getUnreadNotificationCountApi,
    enabled: isAuthenticated,
    refetchInterval: isAuthenticated ? 45_000 : false,
  });
}

export function useNotificationsQuery(
  filters?: NotificationFilters,
  options?: { enabled?: boolean }
) {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  return useQuery({
    queryKey: notificationKeys.list(filters),
    queryFn: () => getNotificationsApi(filters),
    enabled: isAuthenticated && (options?.enabled ?? true),
  });
}

export function useMarkNotificationReadMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: markNotificationReadApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

export function useMarkAllNotificationsReadMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: markAllNotificationsReadApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

export function useDismissNotificationMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: dismissNotificationApi,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}
