import { type Command } from "../domain/commandTypes";

interface Props {
  command: Command;
}

/**
 * Renders the operator-facing failure explanation: a friendly reason, a
 * reference id for support, and next-step guidance tuned to the failure type
 * (retry vs. contact support) — PRD requirement 4.
 */
export function FailureDetails({ command }: Props) {
  if (command.status !== "failed" || !command.failure) return null;
  const { failure } = command;

  const guidance =
    failure.guidance === "retry"
      ? "You can safely retry this command."
      : "Please contact support with the reference below.";

  return (
    <div className="failure-details" role="alert">
      <p className="failure-details__reason">{failure.reason}</p>
      <p className="failure-details__guidance">
        <strong>Next step:</strong> {guidance}
      </p>
      <p className="failure-details__ref">
        Reference <code>{command.referenceId}</code> · code <code>{failure.code}</code>
      </p>
    </div>
  );
}
