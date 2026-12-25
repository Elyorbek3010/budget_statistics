import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Loader2 } from 'lucide-react';
import { confirmPasswordResetApi, parseApiError } from '../api/authApi';

export function ResetPasswordPage() {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(
    token ? null : t('auth.errors.invalidToken')
  );

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSuccess(null);

    if (!token) {
      setError(t('auth.errors.invalidToken'));
      return;
    }
    if (newPassword.length < 8) {
      setError(t('auth.errors.passwordMinLength'));
      return;
    }
    if (newPassword !== confirmPassword) {
      setError(t('auth.errors.passwordMismatch'));
      return;
    }

    setIsLoading(true);
    try {
      const response = await confirmPasswordResetApi({
        token,
        new_password: newPassword,
        new_password_confirm: confirmPassword,
      });
      setSuccess(response.detail || t('auth.resetPasswordSuccess'));
      setNewPassword('');
      setConfirmPassword('');
    } catch (err) {
      setError(
        parseApiError(err, t('auth.errors.resetPasswordFailed')).message
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          <h1>{t('auth.resetPasswordTitle')}</h1>
          <p className="muted">{t('auth.resetPasswordSubtitle')}</p>
        </div>

        {success && (
          <div className="alert-success" role="status">
            {success}
          </div>
        )}
        {error && (
          <div className="alert-error" role="alert">
            {error}
          </div>
        )}

        {!success && (
          <form onSubmit={handleSubmit} noValidate className="auth-form">
            <div className="form-group">
              <label htmlFor="reset-password">{t('auth.newPassword')}</label>
              <input
                id="reset-password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="reset-password-confirm">
                {t('auth.confirmPassword')}
              </label>
              <input
                id="reset-password-confirm"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="primary-button"
            >
              {isLoading ? (
                <>
                  <Loader2 className="spin" size={18} />
                  <span>{t('common.loading')}</span>
                </>
              ) : (
                t('auth.resetPasswordButton')
              )}
            </button>
          </form>
        )}

        <p className="auth-footer muted">
          <Link to="/login" className="text-link">
            {t('auth.goToLogin')}
          </Link>
        </p>
      </section>
    </div>
  );
}
