import React from 'react';
import { cn } from '@/utils/cn';
import type { Size, Variant } from '@/types';

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: Variant;
  size?: Extract<Size, 'sm' | 'md' | 'lg'>;
  dot?: boolean;
}

const variantStyles: Record<Variant, string> = {
  primary: 'bg-mummy-100 text-mummy-700 border-mummy-200',
  secondary: 'bg-sand-100 text-sand-700 border-sand-200',
  outline: 'bg-transparent text-gray-600 border-gray-300',
  ghost: 'bg-gray-100 text-gray-600 border-transparent',
  danger: 'bg-red-100 text-red-700 border-red-200',
  success: 'bg-emerald-100 text-emerald-700 border-emerald-200',
};

const dotColors: Record<Variant, string> = {
  primary: 'bg-mummy-500',
  secondary: 'bg-sand-500',
  outline: 'bg-gray-500',
  ghost: 'bg-gray-500',
  danger: 'bg-red-500',
  success: 'bg-emerald-500',
};

const sizeStyles = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-1 text-xs',
  lg: 'px-3 py-1.5 text-sm',
};

export const Badge = React.forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant = 'primary', size = 'md', dot = false, children, ...props }, ref) => {
    return (
      <span
        ref={ref}
        className={cn(
          'inline-flex items-center gap-1.5 font-medium rounded-full border',
          variantStyles[variant],
          sizeStyles[size],
          className
        )}
        {...props}
      >
        {dot && (
          <span
            className={cn(
              'w-1.5 h-1.5 rounded-full',
              dotColors[variant]
            )}
          />
        )}
        {children}
      </span>
    );
  }
);

Badge.displayName = 'Badge';
