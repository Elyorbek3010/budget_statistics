import { useTranslation } from 'react-i18next';
import { BellOff, CheckCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { NotificationItemData } from '../types';
import { NotificationItem } from './NotificationItem';

interface NotificationDropdownProps {
  notifications: NotificationItemData[];
  isLoading: boolean;
  isError: boolean;
  onMarkRead: (id: string) => void;
  onMarkAllRead: () => void;
  onDismiss: (id: string) => void;
  onNavigate: (url: string) => void;
  onClose: () => void;
}

export function NotificationDropdown({
  notifications,
  isLoading,
  isError,
  onMarkRead,
  onMarkAllRead,
  onDismiss,
  onNavigate,
  onClose,
}: NotificationDropdownProps) {
  const { t } = useTranslation();

  return (
    <div
      className="notification-dropdown"
      role="dialog"
      aria-label={t('notifications.title')}
    >
      <div className="notification-dropdown-header">
        <h3>{t('notifications.title')}</h3>
        <button
          type="button"
          className="text-link-btn"
          onClick={onMarkAllRead}
          disabled={notifications.every((n) => n.is_read)}
        >
          <CheckCheck size={14} />
          <span>{t('notifications.markAllRead')}</span>
        </button>
      </div>

      <div className="notification-dropdown-body">
        {isLoading ? (
          <div className="notification-empty">{t('common.loading')}</div>
        ) : isError ? (
          <div className="notification-empty text-danger">
            {t('notifications.loadError')}
          </div>
        ) : notifications.length === 0 ? (
          <div className="notification-empty">
            <BellOff size={20} />
            <span>{t('notifications.emptyState')}</span>
          </div>
        ) : (
          notifications.slice(0, 6).map((notification) => (
            <NotificationItem
              key={notification.id}
              notification={notification}
              onMarkRead={onMarkRead}
              onDismiss={onDismiss}
              onNavigate={(url) => {
                onClose();
                onNavigate(url);
              }}
              compact
            />
          ))
        )}
      </div>

      <div className="notification-dropdown-footer">
        <Link
          to="/notifications"
          className="notification-view-all"
          onClick={onClose}
        >
          {t('notifications.viewAll')}
        </Link>
      </div>
    </div>
  );
}
