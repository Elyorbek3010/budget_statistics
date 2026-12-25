import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import i18n from '../../i18n';
import {
  ArrowLeftRight,
  BarChart3,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PiggyBank,
  Repeat,
  Settings,
  Sun,
  Tags,
  Target,
  User as UserIcon,
  Wallet,
  X,
} from 'lucide-react';
import { usePreferencesStore } from '../../store/usePreferencesStore';
import { useAuthStore } from '../../store/useAuthStore';
import { updateProfileApi } from '../../features/auth/api/authApi';
import { NotificationBell } from '../../features/notifications/components/NotificationBell';
import type { SupportedLanguage, ThemeMode } from '../types/common';

const LANGUAGES: { code: SupportedLanguage; label: string }[] = [
  { code: 'uz', label: 'UZ' },
  { code: 'ru', label: 'RU' },
  { code: 'en', label: 'EN' },
];

export function AppLayout() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const theme = usePreferencesStore((state) => state.theme);
  const language = usePreferencesStore((state) => state.language);
  const setTheme = usePreferencesStore((state) => state.setTheme);
  const setLanguage = usePreferencesStore((state) => state.setLanguage);

  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const logout = useAuthStore((state) => state.logout);

  const handleLanguageChange = (nextLanguage: SupportedLanguage) => {
    setLanguage(nextLanguage);
    void i18n.changeLanguage(nextLanguage);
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
    setMobileMenuOpen(false);
    await logout();
    navigate('/login', { replace: true });
  };

  const displayName = user
    ? [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email
    : '';

  const navItems = [
    { to: '/', label: t('nav.overview'), icon: LayoutDashboard, end: true },
    { to: '/wallet', label: t('nav.wallet'), icon: Wallet, end: false },
    {
      to: '/transactions',
      label: t('nav.transactions'),
      icon: ArrowLeftRight,
      end: false,
    },
    { to: '/categories', label: t('nav.categories'), icon: Tags, end: false },
    {
      to: '/analytics',
      label: t('nav.analytics'),
      icon: BarChart3,
      end: false,
    },
    { to: '/budgets', label: t('nav.budgets'), icon: Target, end: false },
    {
      to: '/savings-goals',
      label: t('nav.savings'),
      icon: PiggyBank,
      end: false,
    },
    {
      to: '/recurring',
      label: t('nav.recurring'),
      icon: Repeat,
      end: false,
    },
    { to: '/settings', label: t('nav.settings'), icon: Settings, end: false },
  ];

  if (!isAuthenticated) {
    return (
      <div className="app-shell">
        <header className="app-header">
          <div className="header-inner">
            <Link to="/" className="brand">
              <Wallet size={22} />
              <span>{t('app.name')}</span>
            </Link>

            <nav className="nav-links">
              <Link to="/login">{t('nav.login')}</Link>
              <Link to="/register">{t('nav.register')}</Link>
            </nav>

            <div className="header-controls">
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
            </div>
          </div>
        </header>

        <main className="app-main">
          <Outlet />
        </main>
      </div>
    );
  }

  return (
    <div className="saas-shell">
      <aside className={`saas-sidebar ${mobileMenuOpen ? 'open' : ''}`}>
        <div className="sidebar-brand-row">
          <Link
            to="/"
            className="brand"
            onClick={() => setMobileMenuOpen(false)}
          >
            <Wallet size={22} />
            <span>{t('app.name')}</span>
          </Link>
          <button
            type="button"
            className="icon-button mobile-only"
            aria-label={t('nav.closeMenu')}
            onClick={() => setMobileMenuOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label={t('app.name')}>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? 'active' : ''}`
                }
              >
                <Icon size={18} aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            onClick={handleLogout}
            aria-label={t('nav.logout')}
            className="control-button logout-button"
            style={{ width: '100%' }}
          >
            <LogOut size={16} />
            <span>{t('nav.logout')}</span>
          </button>
        </div>
      </aside>

      {mobileMenuOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      <div className="saas-main-wrap">
        <header className="saas-topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-button mobile-only"
              aria-label={t('nav.openMenu')}
              onClick={() => setMobileMenuOpen(true)}
            >
              <Menu size={20} />
            </button>
          </div>

          <div className="header-controls">
            <NotificationBell />
            {user && (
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

            <button
              type="button"
              onClick={handleLogout}
              aria-label={t('nav.logout')}
              className="control-button logout-button desktop-only"
            >
              <LogOut size={16} />
              <span>{t('nav.logout')}</span>
            </button>
          </div>
        </header>

        <main className="saas-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
