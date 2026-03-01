import React from 'react';
import { cn } from '@/utils/cn';
import { Container } from './Container';

interface SectionProps extends React.HTMLAttributes<HTMLElement> {
  containerSize?: 'sm' | 'md' | 'lg' | 'xl' | 'full';
  spacing?: 'sm' | 'md' | 'lg' | 'xl';
  background?: 'white' | 'gray' | 'sand' | 'mummy' | 'dark';
}

const spacingStyles = {
  sm: 'py-8 lg:py-12',
  md: 'py-12 lg:py-16',
  lg: 'py-16 lg:py-24',
  xl: 'py-24 lg:py-32',
};

const backgroundStyles = {
  white: 'bg-white',
  gray: 'bg-gray-50',
  sand: 'bg-sand-50',
  mummy: 'bg-mummy-50',
  dark: 'bg-gray-900 text-white',
};

export const Section = React.forwardRef<HTMLElement, SectionProps>(
  (
    {
      className,
      containerSize = 'xl',
      spacing = 'lg',
      background = 'white',
      children,
      ...props
    },
    ref
  ) => {
    return (
      <section
        ref={ref}
        className={cn(spacingStyles[spacing], backgroundStyles[background], className)}
        {...props}
      >
        <Container size={containerSize}>{children}</Container>
      </section>
    );
  }
);

Section.displayName = 'Section';
