import React from 'react';
import { Section } from '@/components/layout';
import { Card, CardContent } from '@/components/ui';
import { FolderIcon, CodeIcon } from '@/components/icons';
import { cn } from '@/utils/cn';

interface FileItemProps {
  name: string;
  type: 'folder' | 'file';
  indent?: number;
  description?: string;
}

const FileItem: React.FC<FileItemProps> = ({ name, type, indent = 0, description }) => (
  <div 
    className={cn(
      'flex items-center gap-2 py-1.5 px-2 hover:bg-gray-50 rounded transition-colors group',
    )}
    style={{ paddingLeft: `${indent * 16 + 8}px` }}
  >
    {type === 'folder' ? (
      <FolderIcon size={16} className="text-mummy-500 flex-shrink-0" />
    ) : (
      <CodeIcon size={16} className="text-gray-400 flex-shrink-0" />
    )}
    <span className={cn(
      'text-sm',
      type === 'folder' ? 'font-medium text-gray-900' : 'text-gray-600'
    )}>
      {name}
    </span>
    {description && (
      <span className="text-xs text-gray-400 ml-auto opacity-0 group-hover:opacity-100 transition-opacity">
        {description}
      </span>
    )}
  </div>
);

const folderStructure: FileItemProps[] = [
  { name: 'src/', type: 'folder', indent: 0 },
  { name: 'components/', type: 'folder', indent: 1 },
  { name: 'ui/', type: 'folder', indent: 2, description: 'Reusable UI components' },
  { name: 'Button.tsx', type: 'file', indent: 3 },
  { name: 'Input.tsx', type: 'file', indent: 3 },
  { name: 'Card.tsx', type: 'file', indent: 3 },
  { name: 'index.ts', type: 'file', indent: 3 },
  { name: 'layout/', type: 'folder', indent: 2, description: 'Layout components' },
  { name: 'Header.tsx', type: 'file', indent: 3 },
  { name: 'Footer.tsx', type: 'file', indent: 3 },
  { name: 'icons/', type: 'folder', indent: 2, description: 'SVG icon components' },
  { name: 'sections/', type: 'folder', indent: 2, description: 'Page sections' },
  { name: 'hooks/', type: 'folder', indent: 1, description: 'Custom React hooks' },
  { name: 'useLocalStorage.ts', type: 'file', indent: 2 },
  { name: 'useDebounce.ts', type: 'file', indent: 2 },
  { name: 'useMediaQuery.ts', type: 'file', indent: 2 },
  { name: 'types/', type: 'folder', indent: 1, description: 'TypeScript types' },
  { name: 'index.ts', type: 'file', indent: 2 },
  { name: 'constants/', type: 'folder', indent: 1, description: 'App constants' },
  { name: 'utils/', type: 'folder', indent: 1, description: 'Utility functions' },
  { name: 'cn.ts', type: 'file', indent: 2 },
  { name: 'App.tsx', type: 'file', indent: 1, description: 'Root component' },
  { name: 'main.tsx', type: 'file', indent: 1, description: 'Entry point' },
  { name: 'index.css', type: 'file', indent: 1, description: 'Global styles' },
];

export const FolderStructure: React.FC = () => {
  return (
    <Section id="docs" spacing="lg" background="sand">
      <div className="grid lg:grid-cols-2 gap-12 items-center">
        <div>
          <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
            Clean, organized structure
          </h2>
          <p className="text-lg text-gray-600 mb-6">
            A well-structured codebase that AI agents can easily understand and extend. 
            Every file has its place, making it simple to add new features.
          </p>
          <ul className="space-y-3">
            {[
              'Modular component architecture',
              'Reusable custom hooks',
              'Centralized type definitions',
              'Consistent naming conventions',
            ].map((item) => (
              <li key={item} className="flex items-center gap-3 text-gray-700">
                <span className="w-5 h-5 rounded-full bg-mummy-500 text-white flex items-center justify-center text-xs">
                  ✓
                </span>
                {item}
              </li>
            ))}
          </ul>
        </div>

        <Card variant="elevated" padding="none" className="overflow-hidden">
          <div className="bg-gray-900 px-4 py-3 flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-red-500" />
            <div className="w-3 h-3 rounded-full bg-yellow-500" />
            <div className="w-3 h-3 rounded-full bg-green-500" />
            <span className="text-gray-400 text-sm ml-2">Project Structure</span>
          </div>
          <CardContent className="bg-white p-4 max-h-96 overflow-y-auto">
            {folderStructure.map((item, index) => (
              <FileItem key={index} {...item} />
            ))}
          </CardContent>
        </Card>
      </div>
    </Section>
  );
};
