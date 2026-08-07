/**
 * Domain model for the route-command lifecycle (PRD-10).
 *
 * The user-visible lifecycle is intentionally small so operators can reason
 * about it at a glance:
 *
 *   queued -> processing -> confirmed
 *                        \-> failed
 *
 * `confirmed` and `failed` are the two terminal states.
 */

export type CommandStatus = "queued" | "processing" | "confirmed" | "failed";

/** The four commands an operator can issue against a robot on a route. */
export type CommandType = "reroute" | "pause" | "resume" | "return_to_base";

/**
 * The context a command is issued against. Duplicate detection keys off this
 * context (see `targetKey`): the PRD defines "same command" as the most recent
 * submission for the same fleet/route/robot context.
 */
export interface RouteTarget {
  fleetId: string;
  routeId: string;
  robotId: string;
}

/** How the operator should react to a failure. */
export type FailureGuidance = "retry" | "contact_support";

export interface CommandFailure {
  /** Stable machine code, useful for support and instrumentation. */
  code: string;
  /** Short, operator-friendly explanation of what went wrong. */
  reason: string;
  /** Whether retrying is appropriate, or the operator should escalate. */
  guidance: FailureGuidance;
}

export interface Command {
  id: string;
  type: CommandType;
  target: RouteTarget;
  status: CommandStatus;
  /** Reference shown to operators and support when a command fails. */
  referenceId: string;
  /** Epoch millis when the command was submitted (entered `queued`). */
  createdAt: number;
  /** Epoch millis of the most recent status change. */
  updatedAt: number;
  /** Epoch millis when the command reached a terminal state, if it has. */
  terminalAt?: number;
  /** Present only when `status === "failed"`. */
  failure?: CommandFailure;
}

export const TERMINAL_STATUSES: readonly CommandStatus[] = ["confirmed", "failed"];

export function isTerminal(status: CommandStatus): boolean {
  return TERMINAL_STATUSES.includes(status);
}

/** True while a command is still in flight (`queued` or `processing`). */
export function isActive(status: CommandStatus): boolean {
  return !isTerminal(status);
}

/**
 * Stable key for a target context. Two submissions with the same key are
 * considered the "same command" for duplicate-prevention purposes.
 */
export function targetKey(target: RouteTarget): string {
  return `${target.fleetId}::${target.routeId}::${target.robotId}`;
}

const COMMAND_LABELS: Record<CommandType, string> = {
  reroute: "Reroute",
  pause: "Pause",
  resume: "Resume",
  return_to_base: "Return to base",
};

export function commandLabel(type: CommandType): string {
  return COMMAND_LABELS[type];
}

const STATUS_LABELS: Record<CommandStatus, string> = {
  queued: "Queued",
  processing: "Processing",
  confirmed: "Confirmed",
  failed: "Failed",
};

export function statusLabel(status: CommandStatus): string {
  return STATUS_LABELS[status];
}
