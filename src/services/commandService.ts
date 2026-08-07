/**
 * A simulated command backend.
 *
 * The real system would emit lifecycle events over a WebSocket (or be polled).
 * For this feature we don't have that backend, so we stand in for it with a
 * service that:
 *
 *   1. accepts a submission and immediately returns a `queued` command, and
 *   2. pushes `processing` and then a terminal (`confirmed`/`failed`) update to
 *      subscribers over time.
 *
 * The scheduler and RNG are injected so tests can drive time deterministically
 * (see `commandService.test.ts`). In the browser they default to `setTimeout`
 * and `Math.random`.
 */

import { applyTransition } from "../domain/commandMachine";
import {
  type Command,
  type CommandFailure,
  type CommandType,
  type RouteTarget,
} from "../domain/commandTypes";

export interface Scheduler {
  setTimeout(handler: () => void, ms: number): void;
}

const realScheduler: Scheduler = {
  setTimeout: (handler, ms) => {
    setTimeout(handler, ms);
  },
};

export interface CommandServiceOptions {
  scheduler?: Scheduler;
  /** Returns a float in [0, 1). Injected for deterministic tests. */
  random?: () => number;
  /** Returns epoch millis. Injected for deterministic tests. */
  now?: () => number;
  /** Generates unique ids. Injected for deterministic tests. */
  idFactory?: () => string;
  /** Delay before queued -> processing. */
  queueDelayMs?: number;
  /** Delay before processing -> terminal. */
  processingDelayMs?: number;
  /** Probability in [0, 1] that a command fails. */
  failureRate?: number;
}

export type CommandListener = (command: Command) => void;

export interface CommandService {
  submit(target: RouteTarget, type: CommandType): Command;
  subscribe(listener: CommandListener): () => void;
}

/**
 * The catalogue of simulated failures. Each carries operator-friendly copy and
 * a next-step recommendation, satisfying PRD requirement 4 (failure visibility).
 */
export const FAILURE_CATALOG: readonly CommandFailure[] = [
  {
    code: "ROBOT_OFFLINE",
    reason: "The robot went offline and never acknowledged the command.",
    guidance: "retry",
  },
  {
    code: "COMMAND_TIMEOUT",
    reason: "The command timed out before the robot confirmed it.",
    guidance: "retry",
  },
  {
    code: "ROUTE_BLOCKED",
    reason: "The target route is blocked or no longer valid for this robot.",
    guidance: "contact_support",
  },
];

let fallbackCounter = 0;
function defaultIdFactory(): string {
  fallbackCounter += 1;
  const rand = Math.random().toString(36).slice(2, 8);
  return `cmd_${Date.now().toString(36)}_${fallbackCounter}_${rand}`;
}

export function createReferenceId(id: string): string {
  // A short, human-quotable reference derived from the command id.
  return id.slice(-6).toUpperCase();
}

export function createCommandService(options: CommandServiceOptions = {}): CommandService {
  const scheduler = options.scheduler ?? realScheduler;
  const random = options.random ?? Math.random;
  const now = options.now ?? Date.now;
  const idFactory = options.idFactory ?? defaultIdFactory;
  const queueDelayMs = options.queueDelayMs ?? 600;
  const processingDelayMs = options.processingDelayMs ?? 1500;
  const failureRate = options.failureRate ?? 0.25;

  const listeners = new Set<CommandListener>();

  function emit(command: Command): void {
    for (const listener of listeners) listener(command);
  }

  function pickFailure(): CommandFailure {
    const index = Math.min(
      FAILURE_CATALOG.length - 1,
      Math.floor(random() * FAILURE_CATALOG.length),
    );
    // `noUncheckedIndexedAccess` is on, so guard the (impossible) undefined.
    return FAILURE_CATALOG[index] ?? FAILURE_CATALOG[0]!;
  }

  function submit(target: RouteTarget, type: CommandType): Command {
    const id = idFactory();
    const createdAt = now();
    const command: Command = {
      id,
      type,
      target,
      status: "queued",
      referenceId: createReferenceId(id),
      createdAt,
      updatedAt: createdAt,
    };

    // Move to processing after the queue delay.
    scheduler.setTimeout(() => {
      const processing = applyTransition(command, { to: "processing", at: now() });
      emit(processing);

      // Then resolve to a terminal state.
      scheduler.setTimeout(() => {
        const shouldFail = random() < failureRate;
        const terminal = shouldFail
          ? applyTransition(processing, { to: "failed", at: now(), failure: pickFailure() })
          : applyTransition(processing, { to: "confirmed", at: now() });
        emit(terminal);
      }, processingDelayMs);
    }, queueDelayMs);

    return command;
  }

  function subscribe(listener: CommandListener): () => void {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }

  return { submit, subscribe };
}
