import { Header, Footer } from '@/components/layout';
import { Hero, Features, ComponentShowcase, FolderStructure, CTA } from '@/components/sections';

export function App() {
  return (
    <div className="min-h-screen bg-white">
      <Header />
      <main>
        <Hero />
        <Features />
        <ComponentShowcase />
        <FolderStructure />
        <CTA />
      </main>
      <Footer />
    </div>
  );
}
