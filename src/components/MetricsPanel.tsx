import { type MetricsSnapshot } from "../metrics/metrics";

interface Props {
  metrics: MetricsSnapshot;
}

function formatMs(ms: number | null): string {
  if (ms === null) return "—";
  return `${(ms / 1000).toFixed(1)}s`;
}

function formatPct(fraction: number): string {
  return `${Math.round(fraction * 100)}%`;
}

/**
 * A compact instrumentation panel. In production these numbers would come from
 * an analytics backend; here they reflect the in-memory metrics collector so
 * the behaviour is observable during the demo (PRD requirement 6).
 */
export function MetricsPanel({ metrics }: Props) {
  const stats: Array<{ label: string; value: string; hint?: string }> = [
    { label: "Submitted", value: String(metrics.submitted) },
    { label: "Confirmed", value: String(metrics.confirmed) },
    { label: "Failed", value: String(metrics.failed) },
    {
      label: "Duplicates blocked",
      value: String(metrics.duplicatesBlocked),
      hint: "Resubmissions prevented while a command was in flight",
    },
    { label: "Failure rate", value: formatPct(metrics.failureRate) },
    { label: "Avg time to confirm", value: formatMs(metrics.avgTimeToConfirmMs) },
    { label: "Avg time to fail", value: formatMs(metrics.avgTimeToFailMs) },
  ];

  return (
    <dl className="metrics" aria-label="Command metrics">
      {stats.map((stat) => (
        <div className="metrics__cell" key={stat.label} title={stat.hint}>
          <dt className="metrics__label">{stat.label}</dt>
          <dd className="metrics__value">{stat.value}</dd>
        </div>
      ))}
    </dl>
  );
}
