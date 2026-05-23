import { clsx } from 'clsx';
import type { ReactNode } from 'react';

interface BadgeProps {
  children: ReactNode;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'brand';
  className?: string;
}

const variants = {
  default: 'bg-neutral-800 text-neutral-300',
  success: 'bg-emerald-900/50 text-emerald-300 border-emerald-700',
  warning: 'bg-amber-900/50 text-amber-300 border-amber-700',
  danger: 'bg-red-900/50 text-red-300 border-red-700',
  brand: 'bg-gradient-to-r from-brand-900/50 to-accent-900/50 text-accent-300 border-accent-700',
};

export function Badge({ children, variant = 'default', className }: BadgeProps) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium border',
        variants[variant],
        className,
      )}
    >
      {children}
    </span>
  );
}
