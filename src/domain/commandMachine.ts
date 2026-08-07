/**
 * The command lifecycle state machine.
 *
 * Keeping transitions in one place means both the simulated backend and the UI
 * agree on what a "legal" status change is. Illegal transitions (for example,
 * a `confirmed` command flipping to `failed`) are rejected rather than silently
 * applied, which protects the operator from confusing flip-flopping states.
 */

import {
  type Command,
  type CommandFailure,
  type CommandStatus,
  isTerminal,
} from "./commandTypes";

const VALID_TRANSITIONS: Record<CommandStatus, readonly CommandStatus[]> = {
  // A queued command may start processing, or be rejected/confirmed outright.
  queued: ["processing", "confirmed", "failed"],
  processing: ["confirmed", "failed"],
  confirmed: [],
  failed: [],
};

export function canTransition(from: CommandStatus, to: CommandStatus): boolean {
  return VALID_TRANSITIONS[from].includes(to);
}

export interface TransitionInput {
  to: CommandStatus;
  /** Epoch millis for the transition; defaults to `Date.now()`. */
  at?: number;
  /** Required when transitioning to `failed`. */
  failure?: CommandFailure;
}

/**
 * Returns a new Command with the transition applied. Throws on an illegal
 * transition so bugs surface loudly in tests instead of corrupting UI state.
 */
export function applyTransition(command: Command, input: TransitionInput): Command {
  const { to } = input;
  const at = input.at ?? Date.now();

  if (!canTransition(command.status, to)) {
    throw new Error(
      `Illegal command transition: ${command.status} -> ${to} (command ${command.id})`,
    );
  }

  if (to === "failed" && !input.failure) {
    throw new Error(`Transition to "failed" requires a failure reason (command ${command.id})`);
  }

  const next: Command = {
    ...command,
    status: to,
    updatedAt: at,
  };

  if (to === "failed") {
    next.failure = input.failure;
  }

  if (isTerminal(to)) {
    next.terminalAt = at;
  }

  return next;
}
