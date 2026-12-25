import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  CheckCircle2,
  PiggyBank,
  Repeat,
  Trophy,
  X,
  Check,
} from 'lucide-react';
import { formatDateTime } from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import type { NotificationItemData } from '../types';
import {
  buildNotificationParams,
  isSafeInternalRoute,
} from '../utils/notificationHelpers';

interface NotificationItemProps {
  notification: NotificationItemData;
  onMarkRead: (id: string) => void;
  onDismiss: (id: string) => void;
  onNavigate: (url: string) => void;
  compact?: boolean;
}

function renderIcon(type: NotificationItemData['notification_type']) {
  if (type === 'BUDGET_WARNING' || type === 'BUDGET_REACHED') {
    return <AlertTriangle size={16} className="notif-icon warning" />;
  }
  if (type === 'BUDGET_EXCEEDED' || type === 'RECURRING_FAILURE') {
    return <AlertTriangle size={16} className="notif-icon danger" />;
  }
  if (type === 'RECURRING_SUCCESS') {
    return <Repeat size={16} className="notif-icon success" />;
  }
  if (type === 'SAVINGS_COMPLETED') {
    return <Trophy size={16} className="notif-icon success" />;
  }
  return <PiggyBank size={16} className="notif-icon accent" />;
}

export function NotificationItem({
  notification,
  onMarkRead,
  onDismiss,
  onNavigate,
  compact = false,
}: NotificationItemProps) {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);
  const params = buildNotificationParams(notification, t, language);
  const canNavigate = isSafeInternalRoute(notification.action_url);

  const handleOpen = () => {
    if (!notification.is_read) {
      onMarkRead(notification.id);
    }
    if (canNavigate) {
      onNavigate(notification.action_url);
    }
  };

  return (
    <div
      className={`notification-item ${notification.is_read ? 'read' : 'unread'} ${compact ? 'compact' : ''}`}
    >
      <div className="notification-icon-wrap">
        {renderIcon(notification.notification_type)}
      </div>
      <div className="notification-content">
        <button
          type="button"
          className="notification-body-btn"
          onClick={handleOpen}
        >
          <div className="notification-title-row">
            <span className="notification-title">
              {t(notification.title_key, params)}
            </span>
            {!notification.is_read && (
              <span
                className="notification-dot"
                aria-label={t('notifications.unread')}
              />
            )}
          </div>
          <p className="notification-message">
            {t(notification.message_key, params)}
          </p>
          <span className="notification-time">
            {formatDateTime(notification.created_at, language)}
          </span>
        </button>
      </div>
      <div className="notification-item-actions">
        {!notification.is_read && (
          <button
            type="button"
            className="icon-btn"
            aria-label={t('notifications.markRead')}
            title={t('notifications.markRead')}
            onClick={() => onMarkRead(notification.id)}
          >
            <Check size={14} />
          </button>
        )}
        {!notification.is_dismissed && (
          <button
            type="button"
            className="icon-btn"
            aria-label={t('notifications.dismiss')}
            title={t('notifications.dismiss')}
            onClick={() => onDismiss(notification.id)}
          >
            <X size={14} />
          </button>
        )}
        {notification.is_read && !compact && (
          <CheckCircle2
            size={14}
            className="muted"
            aria-label={t('notifications.read')}
          />
        )}
      </div>
    </div>
  );
}
