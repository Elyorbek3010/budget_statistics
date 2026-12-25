import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import { useAuthStore } from '../../../store/useAuthStore';
import { parseApiError } from '../api/authApi';
import { validateLoginForm } from '../validation';

interface LocationState {
  from?: { pathname: string };
}

export function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const login = useAuthStore((state) => state.login);
  const isLoading = useAuthStore((state) => state.isLoading);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setServerError(null);

    const clientErrors = validateLoginForm({ email, password });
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
      await login({ email: email.trim(), password });
      const state = location.state as LocationState | null;
      navigate(state?.from?.pathname || '/', { replace: true });
    } catch (error) {
      const parsed = parseApiError(error, t('auth.errors.loginFailed'));
      setServerError(parsed.message);
      setFieldErrors(parsed.fieldErrors);
    }
  };

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          <h1>{t('auth.loginTitle')}</h1>
          <p className="muted">{t('auth.loginSubtitle')}</p>
        </div>

        {serverError && (
          <div className="alert-error" role="alert">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="auth-form">
          <div className="form-group">
            <label htmlFor="login-email">{t('auth.email')}</label>
            <input
              id="login-email"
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
            <label htmlFor="login-password">{t('auth.password')}</label>
            <div className="password-wrapper">
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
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

          <button
            type="submit"
            disabled={isLoading}
            className="primary-button"
          >
            {isLoading ? (
              <>
                <Loader2 className="spin" size={18} />
                <span>{t('auth.signingIn')}</span>
              </>
            ) : (
              t('auth.signInButton')
            )}
          </button>
        </form>

        <p className="auth-footer muted">
          <Link to="/forgot-password" className="text-link">
            {t('auth.forgotPasswordLink')}
          </Link>
          {' · '}
          <Link to="/verify-email-pending" className="text-link">
            {t('auth.resendVerificationLink')}
          </Link>
        </p>

        <p className="auth-footer muted">
          {t('auth.noAccount')}{' '}
          <Link to="/register" className="text-link">
            {t('auth.goToRegister')}
          </Link>
        </p>
      </section>
    </div>
  );
}
