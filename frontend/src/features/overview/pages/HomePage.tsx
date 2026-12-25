import { useTranslation } from 'react-i18next';
import { useAuthStore } from '../../../store/useAuthStore';

export function HomePage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);

  const displayName = user
    ? [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email
    : '';

  return (
    <section className="card">
      <span className="badge">{t('home.status')}</span>
      <h1>{t('home.title', { name: displayName })}</h1>
      <p className="muted">{t('home.subtitle')}</p>

      {user && (
        <div className="profile-grid">
          <div className="profile-item">
            <span className="profile-label">{t('home.email')}</span>
            <span className="profile-value">{user.email}</span>
          </div>
          <div className="profile-item">
            <span className="profile-label">{t('home.currency')}</span>
            <span className="profile-value">{user.preferred_currency}</span>
          </div>
          <div className="profile-item">
            <span className="profile-label">{t('home.language')}</span>
            <span className="profile-value">
              {user.preferred_language.toUpperCase()}
            </span>
          </div>
          <div className="profile-item">
            <span className="profile-label">{t('home.theme')}</span>
            <span className="profile-value">{user.theme}</span>
          </div>
        </div>
      )}

      <p className="muted" style={{ marginTop: '1.25rem', marginBottom: 0 }}>
        {t('home.nextPhase')}
      </p>
    </section>
  );
}
