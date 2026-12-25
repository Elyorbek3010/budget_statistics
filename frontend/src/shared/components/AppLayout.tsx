import { Link, Outlet, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LogOut, Moon, Sun, User as UserIcon, Wallet } from 'lucide-react';
import { usePreferencesStore } from '../../store/usePreferencesStore';
import { useAuthStore } from '../../store/useAuthStore';
import { updateProfileApi } from '../../features/auth/api/authApi';
import type { SupportedLanguage, ThemeMode } from '../types/common';

const LANGUAGES: { code: SupportedLanguage; label: string }[] = [
  { code: 'uz', label: 'UZ' },
  { code: 'ru', label: 'RU' },
  { code: 'en', label: 'EN' },
];

export function AppLayout() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const theme = usePreferencesStore((state) => state.theme);
  const language = usePreferencesStore((state) => state.language);
  const setTheme = usePreferencesStore((state) => state.setTheme);
  const setLanguage = usePreferencesStore((state) => state.setLanguage);

  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const logout = useAuthStore((state) => state.logout);

  const handleLanguageChange = (nextLanguage: SupportedLanguage) => {
    setLanguage(nextLanguage);
    if (isAuthenticated) {
      void updateProfileApi({ preferred_language: nextLanguage }).catch(
        () => {}
      );
    }
  };

  const handleThemeToggle = () => {
    const nextTheme: ThemeMode = theme === 'light' ? 'dark' : 'light';
    setTheme(nextTheme);
    if (isAuthenticated) {
      void updateProfileApi({ theme: nextTheme }).catch(() => {});
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const displayName = user
    ? [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email
    : '';

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-inner">
          <Link to="/" className="brand">
            <Wallet size={22} />
            <span>{t('app.name')}</span>
          </Link>

          <nav className="nav-links">
            {isAuthenticated ? (
              <Link to="/">{t('nav.home')}</Link>
            ) : (
              <>
                <Link to="/login">{t('nav.login')}</Link>
                <Link to="/register">{t('nav.register')}</Link>
              </>
            )}
          </nav>

          <div className="header-controls">
            {isAuthenticated && user && (
              <div className="user-pill" title={user.email}>
                <UserIcon size={15} />
                <span className="user-pill-name">{displayName}</span>
              </div>
            )}

            <select
              aria-label={t('language.label')}
              value={language}
              onChange={(e) =>
                handleLanguageChange(e.target.value as SupportedLanguage)
              }
              className="control-select"
            >
              {LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={handleThemeToggle}
              aria-label={t('theme.toggle')}
              className="control-button"
            >
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>

            {isAuthenticated && (
              <button
                type="button"
                onClick={handleLogout}
                aria-label={t('nav.logout')}
                className="control-button logout-button"
              >
                <LogOut size={16} />
                <span>{t('nav.logout')}</span>
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
