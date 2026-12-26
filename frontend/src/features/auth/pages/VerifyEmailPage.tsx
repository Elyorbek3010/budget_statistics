import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { parseApiError, verifyEmailApi } from '../api/authApi';

export function VerifyEmailPage() {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>(
    token ? 'loading' : 'error'
  );
  const [message, setMessage] = useState<string>(
    token ? '' : t('auth.errors.invalidToken')
  );

  useEffect(() => {
    if (!token) return;
    let active = true;
    verifyEmailApi(token)
      .then((res) => {
        if (!active) return;
        setStatus('success');
        setMessage(res.detail || t('auth.verifySuccess'));
      })
      .catch((err) => {
        if (!active) return;
        setStatus('error');
        setMessage(parseApiError(err, t('auth.errors.invalidToken')).message);
      });
    return () => {
      active = false;
    };
  }, [token, t]);

  return (
    <div className="auth-container">
      <section className="card auth-card">
        <div className="auth-header">
          {status === 'loading' && <Loader2 className="spin" size={28} />}
          {status === 'success' && <CheckCircle2 size={28} />}
          {status === 'error' && <AlertCircle size={28} />}
          <h1>{t('auth.verifyEmailTitle')}</h1>
        </div>

        {status === 'loading' && (
          <p className="muted">{t('auth.verifyingEmail')}</p>
        )}
        {status === 'success' && (
          <div className="alert-success" role="status">
            {message}
          </div>
        )}
        {status === 'error' && (
          <div className="alert-error" role="alert">
            {message}
          </div>
        )}

        <p className="auth-footer muted">
          <Link to="/login" className="text-link">
            {t('auth.goToLogin')}
          </Link>
          {status === 'error' && (
            <>
              {' · '}
              <Link to="/verify-email-pending" className="text-link">
                {t('auth.resendVerificationLink')}
              </Link>
            </>
          )}
        </p>
      </section>
    </div>
  );
}
