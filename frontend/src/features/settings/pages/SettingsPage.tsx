import { useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { parseApiError, updateProfileApi } from '../../auth/api/authApi';
import type {
  SupportedCurrency,
  SupportedLanguage,
  ThemeMode,
} from '../../../shared/types/common';
import { useAuthStore } from '../../../store/useAuthStore';
import { usePreferencesStore } from '../../../store/usePreferencesStore';

export function SettingsPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const fetchCurrentUser = useAuthStore((state) => state.fetchCurrentUser);
  const setLanguage = usePreferencesStore((state) => state.setLanguage);
  const setCurrency = usePreferencesStore((state) => state.setCurrency);
  const setTheme = usePreferencesStore((state) => state.setTheme);

  const [firstName, setFirstName] = useState(user?.first_name ?? '');
  const [lastName, setLastName] = useState(user?.last_name ?? '');
  const [preferredLanguage, setPreferredLanguage] = useState<SupportedLanguage>(
    user?.preferred_language ?? 'en'
  );
  const [preferredCurrency, setPreferredCurrency] = useState<SupportedCurrency>(
    user?.preferred_currency ?? 'UZS'
  );
  const [themeMode, setThemeMode] = useState<ThemeMode>(user?.theme ?? 'light');
  const [isSaving, setIsSaving] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  useEffect(() => {
    if (user) {
      setFirstName(user.first_name);
      setLastName(user.last_name);
      setPreferredLanguage(user.preferred_language);
      setPreferredCurrency(user.preferred_currency);
      setThemeMode(user.theme);
    }
  }, [user]);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    setIsSaving(true);
    try {
      await updateProfileApi({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        preferred_language: preferredLanguage,
        preferred_currency: preferredCurrency,
        theme: themeMode,
      });
      setLanguage(preferredLanguage);
      setCurrency(preferredCurrency);
      setTheme(themeMode);
      await fetchCurrentUser();
      setFeedback({ type: 'success', text: t('settings.savedSuccess') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('settings.title')}</h1>
        <p className="muted page-subtitle">{t('settings.subtitle')}</p>
      </div>

      {feedback && (
        <div
          className={
            feedback.type === 'success' ? 'alert-success' : 'alert-error'
          }
          role="alert"
        >
          {feedback.text}
        </div>
      )}

      <section className="card" style={{ maxWidth: '560px' }}>
        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-row">
            <div className="form-group">
              <label htmlFor="settings-first-name">
                {t('settings.firstName')}
              </label>
              <input
                id="settings-first-name"
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                className="form-input"
              />
            </div>

            <div className="form-group">
              <label htmlFor="settings-last-name">
                {t('settings.lastName')}
              </label>
              <input
                id="settings-last-name"
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="form-input"
              />
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="settings-language">
              {t('settings.preferredLanguage')}
            </label>
            <select
              id="settings-language"
              value={preferredLanguage}
              onChange={(e) =>
                setPreferredLanguage(e.target.value as SupportedLanguage)
              }
              className="form-input"
            >
              <option value="uz">O&apos;zbek (UZ)</option>
              <option value="ru">Русский (RU)</option>
              <option value="en">English (EN)</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="settings-currency">
              {t('settings.preferredCurrency')}
            </label>
            <select
              id="settings-currency"
              value={preferredCurrency}
              onChange={(e) =>
                setPreferredCurrency(e.target.value as SupportedCurrency)
              }
              className="form-input"
            >
              <option value="UZS">UZS</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="RUB">RUB</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="settings-theme">{t('settings.theme')}</label>
            <select
              id="settings-theme"
              value={themeMode}
              onChange={(e) => setThemeMode(e.target.value as ThemeMode)}
              className="form-input"
            >
              <option value="light">{t('theme.light')}</option>
              <option value="dark">{t('theme.dark')}</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={isSaving}
            className="primary-button btn-inline"
          >
            {isSaving ? t('common.saving') : t('common.save')}
          </button>
        </form>
      </section>
    </div>
  );
}
