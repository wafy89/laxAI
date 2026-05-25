import { type ReactNode } from 'react';
import { clsx } from 'clsx';

interface AlertBannerProps {
  children: ReactNode;
  variant: 'success' | 'error';
  className?: string;
}

const styles: Record<AlertBannerProps['variant'], string> = {
  success: 'border-emerald-800/50 bg-emerald-900/20 text-emerald-400',
  error: 'border-red-800/50 bg-red-900/20 text-red-400',
};

export function AlertBanner({ children, variant, className }: AlertBannerProps) {
  return (
    <div className={clsx('rounded-lg border px-4 py-3 text-sm', styles[variant], className)}>
      {children}
    </div>
  );
}
