/**
 * Instrumentation for the command-status feature (PRD-10, requirement 6).
 *
 * We capture the three metrics the PRD calls out explicitly:
 *   - duplicate submissions that were blocked,
 *   - time-to-confirm and time-to-fail,
 *   - the share of commands that end in `failed`.
 *
 * The collector is a plain in-memory object with no external dependencies so it
 * is trivial to unit test. In a real deployment `record` would also forward
 * events to an analytics sink; here it just aggregates.
 */

export type MetricEvent =
  | { type: "submitted" }
  | { type: "duplicate_blocked" }
  | { type: "confirmed"; timeToTerminalMs: number }
  | { type: "failed"; timeToTerminalMs: number; code: string };

export interface MetricsSnapshot {
  submitted: number;
  confirmed: number;
  failed: number;
  duplicatesBlocked: number;
  /** Fraction of *terminal* commands that failed, in [0, 1]. */
  failureRate: number;
  /** Mean time-to-confirm in ms, or null when nothing has confirmed yet. */
  avgTimeToConfirmMs: number | null;
  /** Mean time-to-fail in ms, or null when nothing has failed yet. */
  avgTimeToFailMs: number | null;
  /** Failure counts broken down by failure code. */
  failuresByCode: Record<string, number>;
}

export interface MetricsCollector {
  record(event: MetricEvent): void;
  snapshot(): MetricsSnapshot;
  reset(): void;
}

export function createMetricsCollector(): MetricsCollector {
  let submitted = 0;
  let duplicatesBlocked = 0;
  const confirmDurations: number[] = [];
  const failDurations: number[] = [];
  const failuresByCode: Record<string, number> = {};

  function mean(values: number[]): number | null {
    if (values.length === 0) return null;
    const total = values.reduce((sum, v) => sum + v, 0);
    return Math.round(total / values.length);
  }

  return {
    record(event) {
      switch (event.type) {
        case "submitted":
          submitted += 1;
          break;
        case "duplicate_blocked":
          duplicatesBlocked += 1;
          break;
        case "confirmed":
          confirmDurations.push(event.timeToTerminalMs);
          break;
        case "failed":
          failDurations.push(event.timeToTerminalMs);
          failuresByCode[event.code] = (failuresByCode[event.code] ?? 0) + 1;
          break;
      }
    },

    snapshot() {
      const confirmed = confirmDurations.length;
      const failed = failDurations.length;
      const terminal = confirmed + failed;
      return {
        submitted,
        confirmed,
        failed,
        duplicatesBlocked,
        failureRate: terminal === 0 ? 0 : failed / terminal,
        avgTimeToConfirmMs: mean(confirmDurations),
        avgTimeToFailMs: mean(failDurations),
        failuresByCode: { ...failuresByCode },
      };
    },

    reset() {
      submitted = 0;
      duplicatesBlocked = 0;
      confirmDurations.length = 0;
      failDurations.length = 0;
      for (const key of Object.keys(failuresByCode)) delete failuresByCode[key];
    },
  };
}
