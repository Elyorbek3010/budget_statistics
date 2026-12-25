import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import { useAuthStore } from '../../../store/useAuthStore';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import { parseApiError } from '../api/authApi';
import { validateRegisterForm } from '../validation';

export function RegisterPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const register = useAuthStore((state) => state.register);
  const isLoading = useAuthStore((state) => state.isLoading);
  const language = usePreferencesStore((state) => state.language);
  const currency = usePreferencesStore((state) => state.currency);
  const theme = usePreferencesStore((state) => state.theme);

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setServerError(null);

    const clientErrors = validateRegisterForm({
      firstName,
      lastName,
      email,
      password,
      confirmPassword,
    });
    if (Object.keys(clientErrors).length > 0) {
      const translated: Record<string, string> = {};
      for (const [key, msgKey] of Object.entries(clientErrors)) {
        translated[key] = t(msgKey);
      }
      setFieldErrors(translated);
      return;
    }

    setFieldErrors({});
    try {
      await register({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        email: email.trim(),
        password,
        password_confirm: confirmPassword,
        preferred_language: language,
        preferred_currency: currency,
        theme,
      });
      navigate(
        `/verify-email-pending?email=${encodeURIComponent(email.trim())}`,
        { replace: true }
      );
    } catch (error) {
      const parsed = parseApiError(error, t('auth.errors.registerFailed'));
      setServerError(parsed.message);
      setFieldErrors(parsed.fieldErrors);
    }
  };

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          <h1>{t('auth.registerTitle')}</h1>
          <p className="muted">{t('auth.registerSubtitle')}</p>
        </div>

        {serverError && (
          <div className="alert-error" role="alert">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="auth-form">
          <div className="form-row">
            <div className="form-group">
              <label htmlFor="register-first-name">{t('auth.firstName')}</label>
              <input
                id="register-first-name"
                type="text"
                autoComplete="given-name"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                aria-invalid={Boolean(fieldErrors.first_name)}
                className="form-input"
                required
              />
              {fieldErrors.first_name && (
                <span className="field-error" role="alert">
                  {fieldErrors.first_name}
                </span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="register-last-name">{t('auth.lastName')}</label>
              <input
                id="register-last-name"
                type="text"
                autoComplete="family-name"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                aria-invalid={Boolean(fieldErrors.last_name)}
                className="form-input"
                required
              />
              {fieldErrors.last_name && (
                <span className="field-error" role="alert">
                  {fieldErrors.last_name}
                </span>
              )}
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="register-email">{t('auth.email')}</label>
            <input
              id="register-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={Boolean(fieldErrors.email)}
              className="form-input"
              required
            />
            {fieldErrors.email && (
              <span className="field-error" role="alert">
                {fieldErrors.email}
              </span>
            )}
          </div>

          <div className="form-group">
            <label htmlFor="register-password">{t('auth.password')}</label>
            <div className="password-wrapper">
              <input
                id="register-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={Boolean(fieldErrors.password)}
                className="form-input"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={
                  showPassword ? t('auth.hidePassword') : t('auth.showPassword')
                }
                className="password-toggle"
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {fieldErrors.password && (
              <span className="field-error" role="alert">
                {fieldErrors.password}
              </span>
            )}
          </div>

          <div className="form-group">
            <label htmlFor="register-confirm-password">
              {t('auth.confirmPassword')}
            </label>
            <input
              id="register-confirm-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              aria-invalid={Boolean(fieldErrors.password_confirm)}
              className="form-input"
              required
            />
            {fieldErrors.password_confirm && (
              <span className="field-error" role="alert">
                {fieldErrors.password_confirm}
              </span>
            )}
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="primary-button"
          >
            {isLoading ? (
              <>
                <Loader2 className="spin" size={18} />
                <span>{t('auth.creatingAccount')}</span>
              </>
            ) : (
              t('auth.createAccountButton')
            )}
          </button>
        </form>

        <p className="auth-footer muted">
          {t('auth.haveAccount')}{' '}
          <Link to="/login" className="text-link">
            {t('auth.goToLogin')}
          </Link>
        </p>
      </section>
    </div>
  );
}
