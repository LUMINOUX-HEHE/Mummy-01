import React from 'react';
import { Section } from '@/components/layout';
import { Button } from '@/components/ui';
import { ArrowRightIcon, SparklesIcon } from '@/components/icons';

export const CTA: React.FC = () => {
  return (
    <Section spacing="lg" background="mummy" className="relative overflow-hidden">
      {/* Background decoration */}
      <div className="absolute inset-0 -z-10">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-mummy-400 rounded-full blur-3xl opacity-30" />
      </div>

      <div className="text-center max-w-3xl mx-auto relative z-10">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-white/20 backdrop-blur mb-6">
          <SparklesIcon size={32} className="text-mummy-700" />
        </div>

        <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
          Ready to start building?
        </h2>
        <p className="text-lg text-mummy-800 mb-8">
          Get started with Mummy template and build your next project faster than ever. 
          Perfect for AI-powered code generation.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Button 
            size="lg" 
            className="bg-gray-900 hover:bg-gray-800 text-white"
            rightIcon={<ArrowRightIcon size={18} />}
          >
            Start Building Now
          </Button>
          <Button 
            size="lg" 
            variant="outline"
            className="border-mummy-600 text-mummy-700 hover:bg-mummy-100"
          >
            View on GitHub
          </Button>
        </div>
      </div>
    </Section>
  );
};
