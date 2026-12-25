import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Loader2 } from 'lucide-react';
import { parseApiError, requestPasswordResetApi } from '../api/authApi';

export function ForgotPasswordPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage(null);
    setError(null);
    if (!email.trim()) {
      setError(t('auth.errors.emailRequired'));
      return;
    }

    setIsLoading(true);
    try {
      const response = await requestPasswordResetApi(email.trim());
      setMessage(response.detail || t('auth.forgotPasswordSent'));
    } catch (err) {
      setError(
        parseApiError(err, t('auth.errors.forgotPasswordFailed')).message
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          <h1>{t('auth.forgotPasswordTitle')}</h1>
          <p className="muted">{t('auth.forgotPasswordSubtitle')}</p>
        </div>

        {message && (
          <div className="alert-success" role="status">
            {message}
          </div>
        )}
        {error && (
          <div className="alert-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="auth-form">
          <div className="form-group">
            <label htmlFor="forgot-email">{t('auth.email')}</label>
            <input
              id="forgot-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="form-input"
              required
            />
          </div>

          <button type="submit" disabled={isLoading} className="primary-button">
            {isLoading ? (
              <>
                <Loader2 className="spin" size={18} />
                <span>{t('common.loading')}</span>
              </>
            ) : (
              t('auth.sendResetLinkButton')
            )}
          </button>
        </form>

        <p className="auth-footer muted">
          <Link to="/login" className="text-link">
            {t('auth.goToLogin')}
          </Link>
        </p>
      </section>
    </div>
  );
}
