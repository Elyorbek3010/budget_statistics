import axios, {
  AxiosError,
  type InternalAxiosRequestConfig,
} from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

interface TokenBridge {
  getAccessToken: () => string | null;
  setAccessToken: (token: string) => void;
  onAuthFailure: () => void;
}

let tokenBridge: TokenBridge = {
  getAccessToken: () => null,
  setAccessToken: () => {},
  onAuthFailure: () => {},
};

let inMemoryCsrfToken: string | null = null;

export function registerAuthBridge(bridge: TokenBridge): void {
  tokenBridge = bridge;
}

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function readCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const prefix = `${name}=`;
  const parts = document.cookie.split(';');
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

export function getCsrfToken(): string | null {
  return readCookie('csrftoken') || inMemoryCsrfToken;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
});

export async function ensureCsrfToken(): Promise<string | null> {
  const existing = getCsrfToken();
  if (existing) return existing;
  try {
    const { data } = await apiClient.get<{ csrfToken: string }>('/auth/csrf/');
    if (data?.csrfToken) {
      inMemoryCsrfToken = data.csrfToken;
      return data.csrfToken;
    }
  } catch {
    // Ignore if CSRF endpoint is unreachable (e.g. offline)
  }
  return null;
}

const AUTH_BYPASS_PATHS = [
  '/auth/login/',
  '/auth/register/',
  '/auth/token/refresh/',
  '/auth/csrf/',
];

const UNSAFE_METHODS = new Set(['post', 'put', 'patch', 'delete']);

let refreshPromise: Promise<string> | null = null;

async function performTokenRefresh(): Promise<string> {
  await ensureCsrfToken();
  const response = await apiClient.post<{ access: string }>(
    '/auth/token/refresh/',
    {}
  );
  const newAccessToken = response.data.access;
  tokenBridge.setAccessToken(newAccessToken);
  return newAccessToken;
}

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = tokenBridge.getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    const method = (config.method || 'get').toLowerCase();
    if (UNSAFE_METHODS.has(method)) {
      const csrf = getCsrfToken();
      if (csrf && !config.headers['X-CSRFToken']) {
        config.headers['X-CSRFToken'] = csrf;
      }
    }

    return config;
  },
  (error) => Promise.reject(error)
);

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined;
    const status = error.response?.status;
    const requestUrl = originalRequest?.url ?? '';

    const isAuthBypass = AUTH_BYPASS_PATHS.some((path) =>
      requestUrl.includes(path)
    );

    if (
      status !== 401 ||
      !originalRequest ||
      originalRequest._retry ||
      isAuthBypass
    ) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      if (!refreshPromise) {
        refreshPromise = performTokenRefresh().finally(() => {
          refreshPromise = null;
        });
      }

      const freshToken = await refreshPromise;
      originalRequest.headers.Authorization = `Bearer ${freshToken}`;
      return apiClient(originalRequest);
    } catch (refreshError) {
      tokenBridge.onAuthFailure();
      return Promise.reject(refreshError);
    }
  }
);
