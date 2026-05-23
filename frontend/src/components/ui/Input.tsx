import { type InputHTMLAttributes, forwardRef } from 'react';
import { clsx } from 'clsx';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, className, id, ...props }, ref) => {
    const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={inputId} className="block text-sm font-medium text-neutral-300">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={inputId}
          className={clsx(
            'w-full rounded-lg border bg-neutral-900 px-3 py-2.5 text-sm text-neutral-100 transition-colors',
            'placeholder:text-neutral-500',
            'focus:outline-none focus:ring-2 focus:ring-accent-500/40 focus:border-accent-500',
            error
              ? 'border-red-500 focus:ring-red-500/40 focus:border-red-500'
              : 'border-neutral-700 hover:border-neutral-600',
            className,
          )}
          {...props}
        />
        {error && <p className="text-xs text-red-400">{error}</p>}
      </div>
    );
  },
);
