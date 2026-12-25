import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { TrendingDown, TrendingUp } from 'lucide-react';
import type { SupportedCurrency } from '../../../shared/types/common';
import { formatMoney } from '../../../shared/utils/formatters';
import { usePreferencesStore } from '../../../store/usePreferencesStore';
import {
  CategoryIcon,
  getCategoryDisplayName,
} from '../../categories/utils/categoryHelpers';
import {
  useAnalyticsCategoriesQuery,
  useAnalyticsComparisonQuery,
  useAnalyticsOverviewQuery,
  useAnalyticsTrendsQuery,
} from '../api/analyticsApi';
import type { AnalyticsInterval, AnalyticsPeriod } from '../types';

export function AnalyticsPage() {
  const { t } = useTranslation();
  const language = usePreferencesStore((state) => state.language);
  const preferredCurrency = usePreferencesStore((state) => state.currency);

  const [currency, setCurrency] =
    useState<SupportedCurrency>(preferredCurrency);
  const [period, setPeriod] = useState<AnalyticsPeriod>('monthly');
  const [interval, setInterval] = useState<AnalyticsInterval>('daily');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const browserTz = useMemo(() => {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
    } catch {
      return 'UTC';
    }
  }, []);

  const dateRangeInvalid =
    Boolean(dateFrom && dateTo) && new Date(dateFrom) > new Date(dateTo);

  const baseParams = useMemo(
    () => ({
      currency,
      period,
      date_from: !dateRangeInvalid && dateFrom ? dateFrom : undefined,
      date_to: !dateRangeInvalid && dateTo ? dateTo : undefined,
      tz: browserTz,
    }),
    [currency, period, dateFrom, dateTo, dateRangeInvalid, browserTz]
  );

  const overviewQuery = useAnalyticsOverviewQuery(baseParams);
  const comparisonQuery = useAnalyticsComparisonQuery(baseParams);
  const trendsQuery = useAnalyticsTrendsQuery({ ...baseParams, interval });
  const expenseCatQuery = useAnalyticsCategoriesQuery({
    ...baseParams,
    category_type: 'EXPENSE',
  });
  const incomeCatQuery = useAnalyticsCategoriesQuery({
    ...baseParams,
    category_type: 'INCOME',
  });

  const trendChartData = useMemo(
    () =>
      (trendsQuery.data?.points ?? []).map((pt) => ({
        label: pt.period_label,
        income: Number(pt.income),
        expenses: Number(pt.expenses),
        netCashFlow: Number(pt.net_cash_flow),
      })),
    [trendsQuery.data]
  );

  const expenseDonutData = useMemo(
    () =>
      (expenseCatQuery.data?.categories ?? []).map((cat) => ({
        name: getCategoryDisplayName(
          {
            name: cat.category_name,
            is_system: Boolean(cat.system_key),
            system_key: cat.system_key,
          },
          t
        ),
        value: Number(cat.total_amount),
        percentage: cat.percentage,
        color: cat.color || '#2563EB',
        rawAmount: cat.total_amount,
      })),
    [expenseCatQuery.data, t]
  );

  const renderChangeBadge = (pct: string | null | undefined) => {
    if (pct === null || pct === undefined) {
      return (
        <span className="muted" style={{ fontSize: '0.78rem' }}>
          {t('analytics.noPreviousData')}
        </span>
      );
    }
    const num = Number(pct);
    const positive = num >= 0;
    return (
      <span
        className={`comparison-badge ${positive ? 'positive' : 'negative'}`}
      >
        {positive ? <TrendingUp size={13} /> : <TrendingDown size={13} />}
        <span>
          {positive ? '+' : ''}
          {pct}% {t('analytics.vsPrevious')}
        </span>
      </span>
    );
  };

  const hasError =
    overviewQuery.isError ||
    trendsQuery.isError ||
    expenseCatQuery.isError ||
    incomeCatQuery.isError;

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('analytics.title')}</h1>
        <p className="muted page-subtitle">{t('analytics.subtitle')}</p>
      </div>

      {/* Filters */}
      <section className="card">
        <div className="filters-grid">
          <div className="form-group">
            <label htmlFor="an-currency">{t('transactions.currency')}</label>
            <select
              id="an-currency"
              value={currency}
              onChange={(e) =>
                setCurrency(e.target.value as SupportedCurrency)
              }
              className="form-input"
            >
              <option value="UZS">UZS</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="RUB">RUB</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="an-period">{t('analytics.period')}</label>
            <select
              id="an-period"
              value={period}
              onChange={(e) => setPeriod(e.target.value as AnalyticsPeriod)}
              className="form-input"
            >
              <option value="daily">{t('analytics.periods.daily')}</option>
              <option value="weekly">{t('analytics.periods.weekly')}</option>
              <option value="monthly">{t('analytics.periods.monthly')}</option>
              <option value="yearly">{t('analytics.periods.yearly')}</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="an-interval">{t('analytics.interval')}</label>
            <select
              id="an-interval"
              value={interval}
              onChange={(e) =>
                setInterval(e.target.value as AnalyticsInterval)
              }
              className="form-input"
            >
              <option value="daily">{t('analytics.intervals.daily')}</option>
              <option value="weekly">{t('analytics.intervals.weekly')}</option>
              <option value="monthly">{t('analytics.intervals.monthly')}</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="an-date-from">{t('transactions.dateFrom')}</label>
            <input
              id="an-date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="an-date-to">{t('transactions.dateTo')}</label>
            <input
              id="an-date-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="form-input"
            />
          </div>
        </div>

        {dateRangeInvalid && (
          <div
            className="alert-error"
            role="alert"
            style={{ marginTop: '0.75rem', marginBottom: 0 }}
          >
            {t('transactions.errors.invalidDateRange')}
          </div>
        )}
      </section>

      {hasError && (
        <div className="alert-error" role="alert">
          {t('analytics.loadError')}
        </div>
      )}

      {/* Summary Cards */}
      {overviewQuery.isLoading ? (
        <div className="skeleton-grid">
          <div className="skeleton-card" />
          <div className="skeleton-card" />
          <div className="skeleton-card" />
          <div className="skeleton-card" />
        </div>
      ) : (
        overviewQuery.data && (
          <div className="analytics-kpi-grid">
            <div className="card kpi-card">
              <span className="profile-label">
                {t('analytics.totalIncome')} ({currency})
              </span>
              <div className="kpi-value income">
                {formatMoney(
                  overviewQuery.data.total_income,
                  currency,
                  language
                )}
              </div>
              {renderChangeBadge(comparisonQuery.data?.income_percentage_change)}
            </div>

            <div className="card kpi-card">
              <span className="profile-label">
                {t('analytics.totalExpenses')} ({currency})
              </span>
              <div className="kpi-value expense">
                {formatMoney(
                  overviewQuery.data.total_expenses,
                  currency,
                  language
                )}
              </div>
              {renderChangeBadge(
                comparisonQuery.data?.expense_percentage_change
              )}
            </div>

            <div className="card kpi-card">
              <span className="profile-label">
                {t('analytics.netCashFlow')} ({currency})
              </span>
              <div className="kpi-value">
                {formatMoney(
                  overviewQuery.data.net_cash_flow,
                  currency,
                  language
                )}
              </div>
              {comparisonQuery.data && (
                <span className="muted" style={{ fontSize: '0.78rem' }}>
                  {t('analytics.previousPeriod')}:{' '}
                  {formatMoney(
                    comparisonQuery.data.previous_net_cash_flow,
                    currency,
                    language
                  )}
                </span>
              )}
            </div>

            <div className="card kpi-card">
              <span className="profile-label">{t('analytics.savingsRate')}</span>
              <div className="kpi-value">
                {overviewQuery.data.savings_rate}%
              </div>
              <span className="muted" style={{ fontSize: '0.78rem' }}>
                {t('analytics.transactionsCount', {
                  count: overviewQuery.data.transaction_count,
                })}
              </span>
            </div>
          </div>
        )
      )}

      {/* Charts */}
      <div className="analytics-charts-grid">
        <section className="card">
          <h2 className="chart-title">{t('analytics.incomeVsExpenseChart')}</h2>
          {trendsQuery.isLoading ? (
            <div className="skeleton-card" style={{ height: 260 }} />
          ) : trendChartData.length === 0 ? (
            <p className="muted">{t('analytics.emptyChart')}</p>
          ) : (
            <div style={{ width: '100%', height: 270 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trendChartData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="label" fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Bar
                    dataKey="income"
                    name={t('transactions.income')}
                    fill="#16a34a"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="expenses"
                    name={t('transactions.expense')}
                    fill="#dc2626"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="card">
          <h2 className="chart-title">{t('analytics.spendingTrendsChart')}</h2>
          {trendsQuery.isLoading ? (
            <div className="skeleton-card" style={{ height: 260 }} />
          ) : trendChartData.length === 0 ? (
            <p className="muted">{t('analytics.emptyChart')}</p>
          ) : (
            <div style={{ width: '100%', height: 270 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trendChartData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="label" fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="expenses"
                    name={t('transactions.expense')}
                    stroke="#dc2626"
                    fill="#dc2626"
                    fillOpacity={0.18}
                  />
                  <Area
                    type="monotone"
                    dataKey="netCashFlow"
                    name={t('analytics.netCashFlow')}
                    stroke="#2563eb"
                    fill="#2563eb"
                    fillOpacity={0.14}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="card">
          <h2 className="chart-title">{t('analytics.expenseBreakdownChart')}</h2>
          {expenseCatQuery.isLoading ? (
            <div className="skeleton-card" style={{ height: 260 }} />
          ) : expenseDonutData.length === 0 ? (
            <p className="muted">{t('analytics.emptyExpenses')}</p>
          ) : (
            <div className="donut-layout">
              <div style={{ width: '100%', height: 230 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={expenseDonutData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={85}
                      paddingAngle={2}
                    >
                      {expenseDonutData.map((entry, idx) => (
                        <Cell key={`${entry.name}-${idx}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="breakdown-list">
                {expenseDonutData.map((item, idx) => (
                  <div key={`${item.name}-${idx}`} className="breakdown-row">
                    <div className="breakdown-left">
                      <span
                        className="color-dot"
                        style={{ backgroundColor: item.color }}
                      />
                      <span>{item.name}</span>
                    </div>
                    <div className="breakdown-right">
                      <strong>
                        {formatMoney(item.rawAmount, currency, language)}
                      </strong>
                      <span className="muted">{item.percentage}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>

        <section className="card">
          <h2 className="chart-title">{t('analytics.incomeBreakdownTitle')}</h2>
          {incomeCatQuery.isLoading ? (
            <div className="skeleton-card" style={{ height: 260 }} />
          ) : !(incomeCatQuery.data?.categories.length ?? 0) ? (
            <p className="muted">{t('analytics.emptyIncome')}</p>
          ) : (
            <div className="breakdown-list">
              {incomeCatQuery.data?.categories.map((cat) => {
                const label = getCategoryDisplayName(
                  {
                    name: cat.category_name,
                    is_system: Boolean(cat.system_key),
                    system_key: cat.system_key,
                  },
                  t
                );
                return (
                  <div key={cat.category_id} className="income-breakdown-item">
                    <div className="breakdown-row">
                      <div className="breakdown-left">
                        <span
                          className="category-icon-badge"
                          style={{ backgroundColor: cat.color || '#16a34a' }}
                        >
                          <CategoryIcon icon={cat.icon} size={14} />
                        </span>
                        <span>{label}</span>
                      </div>
                      <div className="breakdown-right">
                        <strong>
                          {formatMoney(cat.total_amount, currency, language)}
                        </strong>
                        <span className="muted">{cat.percentage}%</span>
                      </div>
                    </div>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{
                          width: `${Math.min(100, Number(cat.percentage))}%`,
                          backgroundColor: cat.color || '#16a34a',
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
