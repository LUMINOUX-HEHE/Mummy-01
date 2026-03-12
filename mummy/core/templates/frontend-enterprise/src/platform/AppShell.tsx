import type { ReactNode } from 'react';

type AppShellProps = {
  title: string;
  sidebar: ReactNode;
  children: ReactNode;
};

export function AppShell({ title, sidebar, children }: AppShellProps) {
  return (
    <div className="enterprise-shell">
      <aside className="enterprise-sidebar">{sidebar}</aside>
      <main className="enterprise-main">
        <header className="enterprise-header">
          <h1>{title}</h1>
        </header>
        <section className="enterprise-content">{children}</section>
      </main>
    </div>
  );
}
