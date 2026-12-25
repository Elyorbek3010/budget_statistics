import type { TFunction } from 'i18next';
import {
  Banknote,
  Briefcase,
  Car,
  Film,
  Gift,
  GraduationCap,
  HeartPulse,
  Home,
  Laptop,
  MoreHorizontal,
  Plane,
  PlusCircle,
  Repeat,
  ShoppingBag,
  Tag,
  TrendingUp,
  Users,
  Utensils,
  Zap,
  type LucideIcon,
} from 'lucide-react';
import type { CategoryItem } from '../types';

const ICON_MAP: Record<string, LucideIcon> = {
  banknote: Banknote,
  laptop: Laptop,
  briefcase: Briefcase,
  'trending-up': TrendingUp,
  gift: Gift,
  'plus-circle': PlusCircle,
  utensils: Utensils,
  car: Car,
  home: Home,
  zap: Zap,
  'heart-pulse': HeartPulse,
  'shopping-bag': ShoppingBag,
  'graduation-cap': GraduationCap,
  film: Film,
  plane: Plane,
  users: Users,
  repeat: Repeat,
  'more-horizontal': MoreHorizontal,
  tag: Tag,
};

export function getCategoryDisplayName(
  category: Pick<CategoryItem, 'name' | 'is_system' | 'system_key'>,
  t: TFunction
): string {
  if (category.is_system && category.system_key) {
    return t(`categories.system.${category.system_key}`, {
      defaultValue: category.name,
    });
  }
  return category.name;
}

export function CategoryIcon({
  icon,
  size = 16,
}: {
  icon: string;
  size?: number;
}) {
  const IconComponent = ICON_MAP[icon] ?? Tag;
  return <IconComponent size={size} aria-hidden="true" />;
}
