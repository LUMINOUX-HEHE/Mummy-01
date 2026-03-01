import React from 'react';
import { Section } from '@/components/layout';
import { Card, CardContent } from '@/components/ui';
import {
  CodeIcon,
  LayersIcon,
  ZapIcon,
  BoxIcon,
  PaletteIcon,
  SparklesIcon,
} from '@/components/icons';

const features = [
  {
    icon: <CodeIcon size={24} />,
    title: 'TypeScript First',
    description:
      'Full TypeScript support with strict type checking. Every component, hook, and utility is fully typed for a great developer experience.',
  },
  {
    icon: <LayersIcon size={24} />,
    title: 'Component Library',
    description:
      'Pre-built UI components like Button, Input, Card, Avatar, and more. All components are customizable and follow best practices.',
  },
  {
    icon: <ZapIcon size={24} />,
    title: 'Lightning Fast',
    description:
      'Built with Vite for instant HMR and optimized production builds. Your apps load fast and run smooth.',
  },
  {
    icon: <PaletteIcon size={24} />,
    title: 'Tailwind CSS v4',
    description:
      'Latest Tailwind CSS with custom theme colors. Beautiful design system ready for your brand.',
  },
  {
    icon: <BoxIcon size={24} />,
    title: 'Modular Structure',
    description:
      'Well-organized folder structure with components, hooks, types, and utilities. Easy to navigate and extend.',
  },
  {
    icon: <SparklesIcon size={24} />,
    title: 'AI Agent Ready',
    description:
      'Designed specifically for AI code generation. Clear patterns and conventions that AI models understand.',
  },
];

export const Features: React.FC = () => {
  return (
    <Section id="features" spacing="lg" background="gray">
      <div className="text-center mb-12">
        <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
          Everything you need to build fast
        </h2>
        <p className="text-lg text-gray-600 max-w-2xl mx-auto">
          A comprehensive template with all the tools and components for modern web development.
        </p>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {features.map((feature) => (
          <Card key={feature.title} variant="bordered" hover>
            <CardContent>
              <div className="w-12 h-12 rounded-xl bg-mummy-100 text-mummy-600 flex items-center justify-center mb-4">
                {feature.icon}
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                {feature.title}
              </h3>
              <p className="text-gray-600">{feature.description}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </Section>
  );
};
