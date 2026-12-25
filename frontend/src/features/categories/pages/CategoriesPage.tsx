import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Plus } from 'lucide-react';
import { parseApiError } from '../../auth/api/authApi';
import {
  useCategoriesQuery,
  useCreateCategoryMutation,
  useDeactivateCategoryMutation,
} from '../api/categoryApi';
import type { CategoryType } from '../types';
import {
  CategoryIcon,
  getCategoryDisplayName,
} from '../utils/categoryHelpers';

export function CategoriesPage() {
  const { t } = useTranslation();
  const categoriesQuery = useCategoriesQuery({ is_active: true });
  const createMutation = useCreateCategoryMutation();
  const deactivateMutation = useDeactivateCategoryMutation();

  const [name, setName] = useState('');
  const [categoryType, setCategoryType] = useState<CategoryType>('EXPENSE');
  const [color, setColor] = useState('#2563EB');
  const [feedback, setFeedback] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const handleCreate = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFeedback(null);
    if (!name.trim()) return;
    try {
      await createMutation.mutateAsync({
        name: name.trim(),
        category_type: categoryType,
        color,
      });
      setName('');
      setFeedback({ type: 'success', text: t('categories.createdSuccess') });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const handleDeactivate = async (id: string) => {
    setFeedback(null);
    try {
      await deactivateMutation.mutateAsync(id);
      setFeedback({
        type: 'success',
        text: t('categories.deactivatedSuccess'),
      });
    } catch (error) {
      const parsed = parseApiError(error, t('common.errorGeneric'));
      setFeedback({ type: 'error', text: parsed.message });
    }
  };

  const categories = categoriesQuery.data ?? [];
  const systemCategories = categories.filter((c) => c.is_system);
  const customCategories = categories.filter((c) => !c.is_system);

  return (
    <div className="page-stack">
      <div>
        <h1 className="page-title">{t('categories.title')}</h1>
        <p className="muted page-subtitle">{t('categories.subtitle')}</p>
      </div>

      {feedback && (
        <div
          className={
            feedback.type === 'success' ? 'alert-success' : 'alert-error'
          }
          role="alert"
        >
          {feedback.text}
        </div>
      )}

      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('categories.addCustom')}</h2>
        <form onSubmit={handleCreate} className="inline-form">
          <div className="form-group" style={{ flex: 1 }}>
            <label htmlFor="cat-name">{t('categories.name')}</label>
            <input
              id="cat-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="form-input"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="cat-type">{t('transactions.type')}</label>
            <select
              id="cat-type"
              value={categoryType}
              onChange={(e) => setCategoryType(e.target.value as CategoryType)}
              className="form-input"
            >
              <option value="EXPENSE">{t('transactions.expense')}</option>
              <option value="INCOME">{t('transactions.income')}</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="cat-color">{t('categories.color')}</label>
            <input
              id="cat-color"
              type="color"
              value={color}
              onChange={(e) => setColor(e.target.value)}
              className="color-input"
            />
          </div>

          <button
            type="submit"
            disabled={createMutation.isPending}
            className="primary-button btn-inline"
          >
            <Plus size={16} />
            <span>{t('common.add')}</span>
          </button>
        </form>
      </section>

      {categoriesQuery.isLoading ? (
        <div className="card">
          <p className="muted">{t('common.loading')}</p>
        </div>
      ) : categoriesQuery.isError ? (
        <div className="alert-error" role="alert">
          {t('categories.loadError')}
        </div>
      ) : (
        <>
          <section className="card">
            <h2 style={{ marginTop: 0 }}>{t('categories.customBadge')}</h2>
            {customCategories.length === 0 ? (
              <p className="muted" style={{ marginBottom: 0 }}>
                {t('categories.emptyCustom')}
              </p>
            ) : (
              <div className="category-grid">
                {customCategories.map((cat) => (
                  <div key={cat.id} className="category-chip-card">
                    <div className="category-chip-info">
                      <span
                        className="category-icon-badge"
                        style={{ backgroundColor: cat.color }}
                      >
                        <CategoryIcon icon={cat.icon} size={15} />
                      </span>
                      <div>
                        <div className="category-name">{cat.name}</div>
                        <div className="muted" style={{ fontSize: '0.75rem' }}>
                          {cat.category_type === 'INCOME'
                            ? t('transactions.income')
                            : t('transactions.expense')}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleDeactivate(cat.id)}
                      disabled={deactivateMutation.isPending}
                      className="control-button"
                    >
                      {t('wallet.deactivate')}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card">
            <h2 style={{ marginTop: 0 }}>{t('categories.systemBadge')}</h2>
            <div className="category-grid">
              {systemCategories.map((cat) => (
                <div key={cat.id} className="category-chip-card">
                  <div className="category-chip-info">
                    <span
                      className="category-icon-badge"
                      style={{ backgroundColor: cat.color }}
                    >
                      <CategoryIcon icon={cat.icon} size={15} />
                    </span>
                    <div>
                      <div className="category-name">
                        {getCategoryDisplayName(cat, t)}
                      </div>
                      <div className="muted" style={{ fontSize: '0.75rem' }}>
                        {cat.category_type === 'INCOME'
                          ? t('transactions.income')
                          : t('transactions.expense')}
                      </div>
                    </div>
                  </div>
                  <span className="badge" style={{ marginBottom: 0 }}>
                    {t('categories.systemBadge')}
                  </span>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
