/**
 * `useCommandCenter` is the glue between the command service, the operator's
 * local view of commands, and the metrics collector.
 *
 * Responsibilities:
 *   - keep an ordered list of commands the operator can see,
 *   - apply service updates in real time (no page refresh — PRD requirement 2),
 *   - block duplicate submissions while a command for the same target is in
 *     flight (PRD requirement 3), and
 *   - record instrumentation for every meaningful event (PRD requirement 6).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  type Command,
  type CommandType,
  type RouteTarget,
  isActive,
  targetKey,
} from "../domain/commandTypes";
import { createCommandService, type CommandService } from "../services/commandService";
import {
  createMetricsCollector,
  type MetricsCollector,
  type MetricsSnapshot,
} from "../metrics/metrics";

export interface SubmitResult {
  ok: boolean;
  /** Set when the submission was blocked as a duplicate. */
  blockedBy?: Command;
  /** The newly created command when `ok` is true. */
  command?: Command;
}

export interface CommandCenter {
  commands: Command[];
  metrics: MetricsSnapshot;
  /** Map of active target key -> the in-flight command for that target. */
  activeByTarget: Map<string, Command>;
  submit(target: RouteTarget, type: CommandType): SubmitResult;
  /** Whether a target currently has an in-flight command. */
  activeCommandFor(target: RouteTarget): Command | undefined;
}

export interface UseCommandCenterOptions {
  service?: CommandService;
  metrics?: MetricsCollector;
  now?: () => number;
}

export function useCommandCenter(options: UseCommandCenterOptions = {}): CommandCenter {
  // Service and metrics collector are created once and kept stable across
  // renders. Callers may inject their own (used heavily in tests).
  const serviceRef = useRef<CommandService | null>(null);
  if (serviceRef.current === null) {
    serviceRef.current = options.service ?? createCommandService();
  }
  const metricsRef = useRef<MetricsCollector | null>(null);
  if (metricsRef.current === null) {
    metricsRef.current = options.metrics ?? createMetricsCollector();
  }
  const now = options.now ?? Date.now;

  const [commands, setCommands] = useState<Command[]>([]);
  const [metrics, setMetrics] = useState<MetricsSnapshot>(() =>
    metricsRef.current!.snapshot(),
  );

  const refreshMetrics = useCallback(() => {
    setMetrics(metricsRef.current!.snapshot());
  }, []);

  // Subscribe to backend updates and fold them into local state.
  useEffect(() => {
    const service = serviceRef.current!;
    const metricsCollector = metricsRef.current!;

    const unsubscribe = service.subscribe((update) => {
      setCommands((prev) => {
        const index = prev.findIndex((c) => c.id === update.id);
        if (index === -1) return prev;
        const next = prev.slice();
        next[index] = update;
        return next;
      });

      if (update.status === "confirmed" || update.status === "failed") {
        const timeToTerminalMs = (update.terminalAt ?? now()) - update.createdAt;
        if (update.status === "confirmed") {
          metricsCollector.record({ type: "confirmed", timeToTerminalMs });
        } else {
          metricsCollector.record({
            type: "failed",
            timeToTerminalMs,
            code: update.failure?.code ?? "UNKNOWN",
          });
        }
        refreshMetrics();
      }
    });

    return unsubscribe;
  }, [now, refreshMetrics]);

  const activeByTarget = useMemo(() => {
    const map = new Map<string, Command>();
    for (const command of commands) {
      if (isActive(command.status)) {
        map.set(targetKey(command.target), command);
      }
    }
    return map;
  }, [commands]);

  const activeCommandFor = useCallback(
    (target: RouteTarget) => activeByTarget.get(targetKey(target)),
    [activeByTarget],
  );

  const submit = useCallback(
    (target: RouteTarget, type: CommandType): SubmitResult => {
      const metricsCollector = metricsRef.current!;
      const service = serviceRef.current!;

      const existing = activeByTarget.get(targetKey(target));
      if (existing) {
        // Duplicate: a command for this target is already in flight.
        metricsCollector.record({ type: "duplicate_blocked" });
        refreshMetrics();
        return { ok: false, blockedBy: existing };
      }

      const command = service.submit(target, type);
      setCommands((prev) => [command, ...prev]);
      metricsCollector.record({ type: "submitted" });
      refreshMetrics();
      return { ok: true, command };
    },
    [activeByTarget, refreshMetrics],
  );

  return { commands, metrics, activeByTarget, submit, activeCommandFor };
}
