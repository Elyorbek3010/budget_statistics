import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { BellOff, CheckCheck, ChevronLeft, ChevronRight } from 'lucide-react';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import {
  useDismissNotificationMutation,
  useMarkAllNotificationsReadMutation,
  useMarkNotificationReadMutation,
  useNotificationsQuery,
} from '../api/notificationsApi';
import { NotificationItem } from '../components/NotificationItem';
import type { NotificationItemData } from '../types';

function formatDateHeading(iso: string, language: string): string {
  const locale = language === 'ru' ? 'ru-RU' : language === 'uz' ? 'uz-UZ' : 'en-US';
  return new Intl.DateTimeFormat(locale, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  }).format(new Date(iso));
}

type ReadFilter = 'all' | 'unread' | 'read';

export function NotificationPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const language = usePreferencesStore((state) => state.language);

  const [filter, setFilter] = useState<ReadFilter>('all');
  const [page, setPage] = useState(1);

  const queryFilters = {
    page,
    is_read: filter === 'all' ? undefined : filter === 'read',
  };

  const notificationsQuery = useNotificationsQuery(queryFilters);
  const markReadMutation = useMarkNotificationReadMutation();
  const markAllReadMutation = useMarkAllNotificationsReadMutation();
  const dismissMutation = useDismissNotificationMutation();

  const rawResults = notificationsQuery.data?.results;
  const hasNext = Boolean(notificationsQuery.data?.next);
  const hasPrevious = Boolean(notificationsQuery.data?.previous);

  const grouped = useMemo(() => {
    const items = rawResults ?? [];
    const map = new Map<string, NotificationItemData[]>();
    for (const item of items) {
      const label = formatDateHeading(item.created_at, language);
      const list = map.get(label) ?? [];
      list.push(item);
      map.set(label, list);
    }
    return Array.from(map.entries());
  }, [rawResults, language]);

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">{t('notifications.title')}</h1>
          <p className="page-subtitle">{t('notifications.subtitle')}</p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => markAllReadMutation.mutate()}
          disabled={markAllReadMutation.isPending}
        >
          <CheckCheck size={16} />
          <span>{t('notifications.markAllRead')}</span>
        </button>
      </div>

      <div className="card">
        <div className="filters-row" role="tablist">
          {(['all', 'unread', 'read'] as ReadFilter[]).map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              className={`btn btn-sm ${filter === key ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => {
                setFilter(key);
                setPage(1);
              }}
            >
              {t(`notifications.filters.${key}`)}
            </button>
          ))}
        </div>

        {notificationsQuery.isLoading ? (
          <div className="empty-state">{t('common.loading')}</div>
        ) : notificationsQuery.isError ? (
          <div className="alert alert-error">{t('notifications.loadError')}</div>
        ) : grouped.length === 0 ? (
          <div className="empty-state">
            <BellOff size={28} />
            <p>{t('notifications.emptyState')}</p>
          </div>
        ) : (
          <div className="notification-groups">
            {grouped.map(([dateLabel, groupItems]) => (
              <section key={dateLabel} className="notification-group">
                <h2 className="notification-date-heading">{dateLabel}</h2>
                <div className="notification-list">
                  {groupItems.map((notification) => (
                    <NotificationItem
                      key={notification.id}
                      notification={notification}
                      onMarkRead={(id) => markReadMutation.mutate(id)}
                      onDismiss={(id) => dismissMutation.mutate(id)}
                      onNavigate={(url) => navigate(url)}
                    />
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}

        {(hasPrevious || hasNext) && (
          <div className="pagination-row">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={!hasPrevious}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft size={14} />
              <span>{t('common.previous')}</span>
            </button>
            <span className="muted">
              {t('common.page')} {page}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={!hasNext}
              onClick={() => setPage((p) => p + 1)}
            >
              <span>{t('common.next')}</span>
              <ChevronRight size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
