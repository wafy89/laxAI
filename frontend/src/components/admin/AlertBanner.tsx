import { type ReactNode } from 'react';
import { clsx } from 'clsx';

interface AlertBannerProps {
  children: ReactNode;
  variant: 'success' | 'error';
  className?: string;
}

const styles: Record<AlertBannerProps['variant'], string> = {
  success: 'border-emerald-300 bg-emerald-50 text-emerald-600 dark:border-emerald-800/50 dark:bg-emerald-900/20 dark:text-emerald-400',
  error: 'border-red-300 bg-red-50 text-red-600 dark:border-red-800/50 dark:bg-red-900/20 dark:text-red-400',
};

export function AlertBanner({ children, variant, className }: AlertBannerProps) {
  return (
    <div className={clsx('rounded-lg border px-4 py-3 text-sm', styles[variant], className)}>
      {children}
    </div>
  );
}
