export type CategoryType = 'INCOME' | 'EXPENSE';

export interface CategoryItem {
  id: string;
  name: string;
  category_type: CategoryType;
  icon: string;
  color: string;
  system_key: string | null;
  is_system: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CategoryFilters {
  category_type?: CategoryType;
  is_active?: boolean;
}

export interface CreateCategoryPayload {
  name: string;
  category_type: CategoryType;
  icon?: string;
  color?: string;
}
