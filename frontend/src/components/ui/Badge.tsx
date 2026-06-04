import { clsx } from 'clsx';
import type { ReactNode } from 'react';

interface BadgeProps {
  children: ReactNode;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'brand';
  className?: string;
}

const variants = {
  default: 'bg-[#f0efed] text-neutral-600 dark:bg-neutral-800 dark:text-neutral-300',
  success: 'bg-emerald-50 text-emerald-600 border-emerald-300 dark:bg-emerald-900/50 dark:text-emerald-300 dark:border-emerald-700',
  warning: 'bg-amber-50 text-amber-600 border-amber-300 dark:bg-amber-900/50 dark:text-amber-300 dark:border-amber-700',
  danger: 'bg-red-50 text-red-600 border-red-300 dark:bg-red-900/50 dark:text-red-300 dark:border-red-700',
  brand: 'bg-cyan-50 text-cyan-600 border-cyan-300 dark:bg-cyan-900/50 dark:text-cyan-300 dark:border-cyan-700',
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
