import type { ReactNode } from 'react';
import { Badge, Button } from '@/components/ui';

type ProductShellProps = {
  children: ReactNode;
};

const navigation = [
  { label: 'Overview', hint: 'Program pulse' },
  { label: 'Projects', hint: 'Execution lanes' },
  { label: 'Calendar', hint: 'Milestones' },
  { label: 'Inbox', hint: 'Team updates' },
  { label: 'Settings', hint: 'Brand and controls' },
];

export function ProductShell({ children }: ProductShellProps) {
  return (
    <div className="product-shell min-h-screen bg-slate-950 text-slate-100">
      <div className="product-shell__backdrop" aria-hidden="true" />
      <div className="mx-auto flex min-h-screen max-w-7xl flex-col gap-6 px-4 py-4 sm:px-6 lg:flex-row lg:px-8">
        <aside className="product-sidebar rounded-[28px] border border-white/10 bg-white/8 p-5 backdrop-blur">
          <div className="space-y-4">
            <div>
              <p className="text-xs uppercase tracking-[0.32em] text-cyan-200/70">MUMMY Product Shell</p>
              <h1 className="mt-2 text-2xl font-semibold text-white">Frontend Workspace</h1>
            </div>
            <Badge variant="success" dot>
              Live product scaffold
            </Badge>
          </div>

          <nav className="mt-8 space-y-2">
            {navigation.map((item) => (
              <button
                key={item.label}
                type="button"
                className="flex w-full items-center justify-between rounded-2xl border border-white/8 bg-white/5 px-4 py-3 text-left transition hover:border-cyan-300/40 hover:bg-cyan-400/10"
              >
                <span>
                  <span className="block text-sm font-medium text-white">{item.label}</span>
                  <span className="block text-xs text-slate-400">{item.hint}</span>
                </span>
                <span className="text-xs text-cyan-200">Open</span>
              </button>
            ))}
          </nav>

          <div className="mt-8 rounded-3xl border border-cyan-300/20 bg-cyan-400/10 p-4">
            <p className="text-sm font-medium text-white">Need another surface?</p>
            <p className="mt-2 text-sm text-slate-300">
              Agents can replace this shell with the exact pages, widgets, and flows the prompt requires.
            </p>
            <div className="mt-4 flex gap-3">
              <Button size="sm">Launch sprint</Button>
              <Button size="sm" variant="ghost">
                Preview theme
              </Button>
            </div>
          </div>
        </aside>

        <main className="min-w-0 flex-1">
          <div className="product-topbar mb-6 flex flex-col gap-3 rounded-[28px] border border-white/10 bg-white/8 p-5 backdrop-blur sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm text-slate-300">Designed for frontend-only product generation</p>
              <h2 className="mt-1 text-3xl font-semibold tracking-tight text-white">
                App shell, not landing-page scaffolding
              </h2>
            </div>
            <div className="flex gap-3">
              <Button variant="outline">Invite reviewers</Button>
              <Button>Open workspace</Button>
            </div>
          </div>

          {children}
        </main>
      </div>
    </div>
  );
}
