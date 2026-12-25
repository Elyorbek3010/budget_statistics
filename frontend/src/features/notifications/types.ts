export type NotificationType =
  | 'BUDGET_WARNING'
  | 'BUDGET_REACHED'
  | 'BUDGET_EXCEEDED'
  | 'RECURRING_SUCCESS'
  | 'RECURRING_FAILURE'
  | 'SAVINGS_MILESTONE'
  | 'SAVINGS_COMPLETED';

export interface NotificationItemData {
  id: string;
  notification_type: NotificationType;
  title_key: string;
  message_key: string;
  payload: Record<string, string>;
  action_url: string;
  is_read: boolean;
  read_at: string | null;
  is_dismissed: boolean;
  dismissed_at: string | null;
  created_at: string;
}

export interface NotificationFilters {
  is_read?: boolean;
  include_dismissed?: boolean;
  page?: number;
}

export interface PaginatedNotifications {
  count: number;
  next: string | null;
  previous: string | null;
  results: NotificationItemData[];
}
