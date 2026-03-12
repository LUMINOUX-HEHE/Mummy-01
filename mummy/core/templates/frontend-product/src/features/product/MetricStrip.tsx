import { Card } from '@/components/ui';

const metrics = [
  { label: 'Active workstreams', value: '12', change: '+18%' },
  { label: 'Pending reviews', value: '34', change: '6 blocked' },
  { label: 'Release confidence', value: '92%', change: 'Green' },
  { label: 'Automation savings', value: '41h', change: 'This week' },
];

export function MetricStrip() {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {metrics.map((metric) => (
        <Card
          key={metric.label}
          variant="elevated"
          className="border border-white/10 bg-slate-900/75 text-slate-100 shadow-[0_20px_80px_rgba(15,23,42,0.45)]"
        >
          <p className="text-sm text-slate-400">{metric.label}</p>
          <div className="mt-4 flex items-end justify-between gap-4">
            <span className="text-3xl font-semibold tracking-tight text-white">{metric.value}</span>
            <span className="rounded-full bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-200">
              {metric.change}
            </span>
          </div>
        </Card>
      ))}
    </div>
  );
}
