import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui';
import { MetricStrip } from './MetricStrip';

const initiatives = [
  {
    name: 'Customer workspace refresh',
    status: 'In build',
    summary: 'New navigation, notifications, and collaboration touchpoints are ready for implementation.',
  },
  {
    name: 'Operations command center',
    status: 'In review',
    summary: 'Analytics, workload balancing, and release-readiness surfaces are aligned for final polish.',
  },
  {
    name: 'Admin policy console',
    status: 'Queued',
    summary: 'Branding controls and permission overlays are staged for the next generation wave.',
  },
];

export function WorkspaceOverview() {
  return (
    <section className="space-y-6">
      <MetricStrip />

      <div className="grid gap-6 xl:grid-cols-[1.55fr_1fr]">
        <Card className="border border-white/10 bg-slate-900/78 text-slate-100 shadow-[0_28px_120px_rgba(15,23,42,0.45)]">
          <CardHeader className="border-white/10">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm text-cyan-200">Workspace overview</p>
                <CardTitle className="mt-1 text-2xl text-white">Replace this with your product's real page graph</CardTitle>
              </div>
              <Badge variant="outline" className="border-cyan-300/30 text-cyan-100">
                Prompt-shaped surface required
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 text-slate-300">
            <p>
              This shell is intentionally app-shaped: it gives agents an operational layout, metric rail, and content
              zones without hard-locking the run into enterprise auth scaffolding.
            </p>
            <div className="grid gap-4 md:grid-cols-3">
              {initiatives.map((initiative) => (
                <div key={initiative.name} className="rounded-3xl border border-white/10 bg-white/5 p-4">
                  <div className="flex items-center justify-between gap-3">
                    <h3 className="text-base font-medium text-white">{initiative.name}</h3>
                    <Badge variant="ghost" className="bg-white/10 text-slate-200">
                      {initiative.status}
                    </Badge>
                  </div>
                  <p className="mt-3 text-sm leading-6 text-slate-300">{initiative.summary}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card className="border border-white/10 bg-slate-900/78 text-slate-100 shadow-[0_28px_120px_rgba(15,23,42,0.45)]">
          <CardHeader className="border-white/10">
            <CardTitle className="text-white">Launch checklist</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm text-slate-300">
            <div className="rounded-2xl border border-emerald-300/20 bg-emerald-400/10 p-4">
              Confirm navigation, surface hierarchy, and keyboard flows.
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
              Replace all starter copy, labels, and widget assumptions with prompt-derived content.
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
              Prune any untouched scaffold that does not map to requested functionality.
            </div>
            <Button fullWidth>Open implementation brief</Button>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
