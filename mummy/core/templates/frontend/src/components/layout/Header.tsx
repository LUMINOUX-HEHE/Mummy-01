import React from 'react';
import { cn } from '@/utils/cn';
import { MummyLogo, MenuIcon, XIcon } from '@/components/icons';
import { Button } from '@/components/ui';
import { useToggle, useIsMobile } from '@/hooks';

interface HeaderProps {
  className?: string;
}

const navItems = [
  { label: 'Features', href: '#features' },
  { label: 'Components', href: '#components' },
  { label: 'Documentation', href: '#docs' },
  { label: 'Templates', href: '#templates' },
];

export const Header: React.FC<HeaderProps> = ({ className }) => {
  const [mobileMenuOpen, toggleMobileMenu, setMobileMenuOpen] = useToggle(false);
  const isMobile = useIsMobile();

  React.useEffect(() => {
    if (!isMobile && mobileMenuOpen) {
      setMobileMenuOpen(false);
    }
  }, [isMobile, mobileMenuOpen, setMobileMenuOpen]);

  return (
    <header
      className={cn(
        'fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-lg border-b border-gray-100',
        className
      )}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <a href="/" className="flex items-center gap-2.5">
            <MummyLogo size={36} />
            <span className="font-bold text-xl text-gray-900">Mummy</span>
          </a>

          {/* Desktop Navigation */}
          <nav className="hidden md:flex items-center gap-8">
            {navItems.map((item) => (
              <a
                key={item.label}
                href={item.href}
                className="text-sm font-medium text-gray-600 hover:text-mummy-600 transition-colors"
              >
                {item.label}
              </a>
            ))}
          </nav>

          {/* Desktop CTA */}
          <div className="hidden md:flex items-center gap-3">
            <Button variant="ghost" size="sm">
              Sign In
            </Button>
            <Button variant="primary" size="sm">
              Get Started
            </Button>
          </div>

          {/* Mobile Menu Button */}
          <button
            className="md:hidden p-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors"
            onClick={toggleMobileMenu}
            aria-label="Toggle menu"
          >
            {mobileMenuOpen ? <XIcon size={24} /> : <MenuIcon size={24} />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation */}
      {mobileMenuOpen && (
        <div className="md:hidden bg-white border-t border-gray-100">
          <nav className="px-4 py-4 space-y-1">
            {navItems.map((item) => (
              <a
                key={item.label}
                href={item.href}
                className="block px-4 py-2.5 text-base font-medium text-gray-600 hover:text-mummy-600 hover:bg-mummy-50 rounded-lg transition-colors"
                onClick={() => setMobileMenuOpen(false)}
              >
                {item.label}
              </a>
            ))}
            <div className="pt-4 space-y-2">
              <Button variant="outline" fullWidth>
                Sign In
              </Button>
              <Button variant="primary" fullWidth>
                Get Started
              </Button>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
};
