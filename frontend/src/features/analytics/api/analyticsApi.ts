import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../../shared/api/client';
import type {
  AnalyticsCategories,
  AnalyticsComparison,
  AnalyticsOverview,
  AnalyticsQueryParams,
  AnalyticsTrends,
} from '../types';

export const analyticsKeys = {
  all: ['analytics'] as const,
  overview: (params: AnalyticsQueryParams) =>
    [...analyticsKeys.all, 'overview', params] as const,
  trends: (params: AnalyticsQueryParams) =>
    [...analyticsKeys.all, 'trends', params] as const,
  categories: (params: AnalyticsQueryParams) =>
    [...analyticsKeys.all, 'categories', params] as const,
  comparison: (params: AnalyticsQueryParams) =>
    [...analyticsKeys.all, 'comparison', params] as const,
};

function buildParams(params: AnalyticsQueryParams): Record<string, string> {
  const query: Record<string, string> = {
    currency: params.currency,
    period: params.period,
  };
  if (params.interval) query.interval = params.interval;
  if (params.category_type) query.category_type = params.category_type;
  if (params.date_from) query.date_from = params.date_from;
  if (params.date_to) query.date_to = params.date_to;
  if (params.tz) query.tz = params.tz;
  return query;
}

export async function getAnalyticsOverviewApi(
  params: AnalyticsQueryParams
): Promise<AnalyticsOverview> {
  const { data } = await apiClient.get<AnalyticsOverview>(
    '/analytics/overview/',
    { params: buildParams(params) }
  );
  return data;
}

export async function getAnalyticsTrendsApi(
  params: AnalyticsQueryParams
): Promise<AnalyticsTrends> {
  const { data } = await apiClient.get<AnalyticsTrends>('/analytics/trends/', {
    params: buildParams(params),
  });
  return data;
}

export async function getAnalyticsCategoriesApi(
  params: AnalyticsQueryParams
): Promise<AnalyticsCategories> {
  const { data } = await apiClient.get<AnalyticsCategories>(
    '/analytics/categories/',
    { params: buildParams(params) }
  );
  return data;
}

export async function getAnalyticsComparisonApi(
  params: AnalyticsQueryParams
): Promise<AnalyticsComparison> {
  const { data } = await apiClient.get<AnalyticsComparison>(
    '/analytics/comparison/',
    { params: buildParams(params) }
  );
  return data;
}

export function useAnalyticsOverviewQuery(params: AnalyticsQueryParams) {
  return useQuery({
    queryKey: analyticsKeys.overview(params),
    queryFn: () => getAnalyticsOverviewApi(params),
  });
}

export function useAnalyticsTrendsQuery(params: AnalyticsQueryParams) {
  return useQuery({
    queryKey: analyticsKeys.trends(params),
    queryFn: () => getAnalyticsTrendsApi(params),
  });
}

export function useAnalyticsCategoriesQuery(params: AnalyticsQueryParams) {
  return useQuery({
    queryKey: analyticsKeys.categories(params),
    queryFn: () => getAnalyticsCategoriesApi(params),
  });
}

export function useAnalyticsComparisonQuery(params: AnalyticsQueryParams) {
  return useQuery({
    queryKey: analyticsKeys.comparison(params),
    queryFn: () => getAnalyticsComparisonApi(params),
  });
}
