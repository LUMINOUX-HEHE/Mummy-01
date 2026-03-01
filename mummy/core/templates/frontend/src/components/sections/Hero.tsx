import React from 'react';
import { Button, Badge } from '@/components/ui';
import { Section } from '@/components/layout';
import { SparklesIcon, ArrowRightIcon } from '@/components/icons';

export const Hero: React.FC = () => {
  return (
    <Section spacing="xl" background="white" className="pt-32 lg:pt-40 relative overflow-hidden">
      {/* Background decoration */}
      <div className="absolute inset-0 -z-10">
        <div className="absolute top-0 left-1/4 w-96 h-96 bg-mummy-200 rounded-full blur-3xl opacity-30" />
        <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-sand-200 rounded-full blur-3xl opacity-40" />
      </div>

      <div className="text-center max-w-4xl mx-auto">
        <Badge variant="primary" size="lg" className="mb-6">
          <SparklesIcon size={14} />
          <span>AI-Powered Vibe Coding</span>
        </Badge>

        <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold text-gray-900 tracking-tight mb-6">
          Build stunning frontends with{' '}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-mummy-500 to-mummy-700">
            Mummy
          </span>
        </h1>

        <p className="text-lg sm:text-xl text-gray-600 mb-10 max-w-2xl mx-auto">
          The ultimate frontend template for AI agents. Generate beautiful, production-ready React applications with TypeScript and Tailwind CSS.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Button size="lg" rightIcon={<ArrowRightIcon size={18} />}>
            Get Started Free
          </Button>
          <Button size="lg" variant="outline">
            View Documentation
          </Button>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-8 mt-16 pt-16 border-t border-gray-100">
          <div>
            <div className="text-3xl sm:text-4xl font-bold text-gray-900">50+</div>
            <div className="text-sm text-gray-500 mt-1">Components</div>
          </div>
          <div>
            <div className="text-3xl sm:text-4xl font-bold text-gray-900">100%</div>
            <div className="text-sm text-gray-500 mt-1">TypeScript</div>
          </div>
          <div>
            <div className="text-3xl sm:text-4xl font-bold text-gray-900">10K+</div>
            <div className="text-sm text-gray-500 mt-1">Downloads</div>
          </div>
        </div>
      </div>
    </Section>
  );
};
