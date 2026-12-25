import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Loader2, MailCheck } from 'lucide-react';
import { parseApiError, resendVerificationApi } from '../api/authApi';

export function VerifyEmailPendingPage() {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const [email, setEmail] = useState(searchParams.get('email') ?? '');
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
      const response = await resendVerificationApi(email.trim());
      setMessage(response.detail || t('auth.resendSuccess'));
    } catch (err) {
      setError(parseApiError(err, t('auth.errors.resendFailed')).message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          <MailCheck size={28} />
          <h1>{t('auth.verifyPendingTitle')}</h1>
          <p className="muted">{t('auth.verifyPendingSubtitle')}</p>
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
            <label htmlFor="resend-email">{t('auth.email')}</label>
            <input
              id="resend-email"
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
              t('auth.resendButton')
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
