import { type ReactNode } from 'react';
import { clsx } from 'clsx';

interface CardProps {
  children: ReactNode;
  className?: string;
  hover?: boolean;
}

export function Card({ children, className, hover }: CardProps) {
  return (
    <div
      className={clsx(
        'rounded-xl border border-[#e8e6e1] bg-white dark:border-neutral-800 dark:bg-neutral-900/50',
        hover && 'transition-all duration-150 hover:border-[#ddd9d2] dark:hover:border-neutral-700 hover:bg-[#f8f7f5] dark:hover:bg-neutral-900',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function CardHeader({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={clsx('border-b border-[#e8e6e1] px-5 py-4 dark:border-neutral-800', className)}>
      {children}
    </div>
  );
}

export function CardContent({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={clsx('px-5 py-4', className)}>{children}</div>;
}
