import { useTranslation } from 'react-i18next';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuthStore } from '../../store/useAuthStore';

interface LocationState {
  from?: {
    pathname: string;
    search?: string;
  };
}

function SessionLoadingScreen() {
  const { t } = useTranslation();
  return (
    <div className="session-loading" role="status" aria-live="polite">
      <Loader2 className="spin" size={24} />
      <span>{t('auth.loadingSession')}</span>
    </div>
  );
}

export function ProtectedRoute() {
  const location = useLocation();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isInitialized = useAuthStore((state) => state.isInitialized);

  if (!isInitialized) {
    return <SessionLoadingScreen />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}

export function GuestRoute() {
  const location = useLocation();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isInitialized = useAuthStore((state) => state.isInitialized);

  if (!isInitialized) {
    return <SessionLoadingScreen />;
  }

  if (isAuthenticated) {
    const state = location.state as LocationState | null;
    const destination = state?.from?.pathname || '/';
    return <Navigate to={destination} replace />;
  }

  return <Outlet />;
}
