import axios from 'axios';
import { apiClient, ensureCsrfToken } from '../../../shared/api/client';
import type {
  AuthResponse,
  DetailResponse,
  LoginPayload,
  ProfileUpdatePayload,
  RegisterPayload,
  RegisterResponse,
  UserProfile,
} from '../types';

export interface ParsedApiError {
  message: string;
  fieldErrors: Record<string, string>;
}

export function parseApiError(
  error: unknown,
  fallbackMessage: string
): ParsedApiError {
  if (!axios.isAxiosError(error) || !error.response) {
    return { message: fallbackMessage, fieldErrors: {} };
  }

  const data = error.response.data;
  if (!data || typeof data !== 'object') {
    return { message: fallbackMessage, fieldErrors: {} };
  }

  const record = data as Record<string, unknown>;
  const fieldErrors: Record<string, string> = {};

  for (const [key, value] of Object.entries(record)) {
    if (key === 'detail') continue;
    if (Array.isArray(value) && typeof value[0] === 'string') {
      fieldErrors[key] = value[0];
    } else if (typeof value === 'string') {
      fieldErrors[key] = value;
    }
  }

  const detail =
    typeof record.detail === 'string'
      ? record.detail
      : Object.values(fieldErrors)[0] || fallbackMessage;

  return { message: detail, fieldErrors };
}

export async function loginApi(payload: LoginPayload): Promise<AuthResponse> {
  await ensureCsrfToken();
  const { data } = await apiClient.post<AuthResponse>('/auth/login/', payload);
  return data;
}

export async function registerApi(
  payload: RegisterPayload
): Promise<RegisterResponse> {
  await ensureCsrfToken();
  const { data } = await apiClient.post<RegisterResponse>(
    '/auth/register/',
    payload
  );
  return data;
}

export async function verifyEmailApi(token: string): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>('/auth/verify-email/', {
    token,
  });
  return data;
}

export async function resendVerificationApi(
  email: string
): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>(
    '/auth/resend-verification/',
    { email }
  );
  return data;
}

export async function requestPasswordResetApi(
  email: string
): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>(
    '/auth/password-reset/request/',
    { email }
  );
  return data;
}

export async function confirmPasswordResetApi(payload: {
  token: string;
  new_password: string;
  new_password_confirm: string;
}): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>(
    '/auth/password-reset/confirm/',
    payload
  );
  return data;
}

export async function requestEmailChangeApi(payload: {
  new_email: string;
  password: string;
}): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>(
    '/users/change-email/request/',
    payload
  );
  return data;
}

export async function verifyEmailChangeApi(
  token: string
): Promise<DetailResponse> {
  const { data } = await apiClient.post<DetailResponse>(
    '/auth/verify-email-change/',
    { token }
  );
  return data;
}

export async function refreshSessionApi(): Promise<{ access: string }> {
  await ensureCsrfToken();
  const { data } = await apiClient.post<{ access: string }>(
    '/auth/token/refresh/',
    {}
  );
  return data;
}

export async function logoutApi(): Promise<void> {
  await ensureCsrfToken();
  await apiClient.post('/auth/logout/', {});
}

export async function getCurrentUserApi(): Promise<UserProfile> {
  const { data } = await apiClient.get<UserProfile>('/users/me/');
  return data;
}

export async function updateProfileApi(
  payload: ProfileUpdatePayload
): Promise<UserProfile> {
  const { data } = await apiClient.patch<UserProfile>('/users/me/', payload);
  return data;
}
