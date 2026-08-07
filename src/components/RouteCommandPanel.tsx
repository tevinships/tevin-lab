import { useEffect, useRef, useState } from "react";
import {
  type Command,
  type CommandType,
  commandLabel,
  statusLabel,
} from "../domain/commandTypes";
import { COMMAND_ORDER, ROBOTS, type RobotRow } from "../data/fixtures";
import { type CommandCenter } from "../hooks/useCommandCenter";
import { CommandStatusBadge } from "./CommandStatusBadge";

interface Props {
  center: CommandCenter;
}

function RobotCard({
  robot,
  active,
  onSubmit,
}: {
  robot: RobotRow;
  active: Command | undefined;
  onSubmit: (robot: RobotRow, type: CommandType) => void;
}) {
  const busy = active !== undefined;

  return (
    <div
      className={`robot-card${busy ? " robot-card--busy" : ""}`}
      data-testid="robot-card"
      data-robot={robot.target.robotId}
      data-busy={busy}
    >
      <div className="robot-card__header">
        <div>
          <h3 className="robot-card__name">{robot.robotName}</h3>
          <p className="robot-card__route">{robot.routeName}</p>
        </div>
        {active ? (
          <CommandStatusBadge status={active.status} />
        ) : (
          <span className="robot-card__idle">Idle</span>
        )}
      </div>

      <div className="robot-card__actions">
        {COMMAND_ORDER.map((type) => {
          // While busy, the *matching* command is the one being repeated, so we
          // mark it explicitly as "in progress". All actions stay focusable so a
          // duplicate attempt can be intercepted and instrumented, but they are
          // visually de-emphasised to discourage resubmission.
          const isInFlight = busy && active!.type === type;
          return (
            <button
              key={type}
              type="button"
              className={`command-button${busy ? " command-button--busy" : ""}${
                isInFlight ? " command-button--inflight" : ""
              }`}
              aria-disabled={busy}
              data-inflight={isInFlight}
              onClick={() => onSubmit(robot, type)}
            >
              {isInFlight ? `${commandLabel(type)} · in progress` : commandLabel(type)}
            </button>
          );
        })}
      </div>

      {active && (
        <p className="robot-card__notice" role="status">
          {commandLabel(active.type)} is {statusLabel(active.status).toLowerCase()} — resubmissions
          for this robot are blocked until it settles.
        </p>
      )}
    </div>
  );
}

/**
 * The command console. Submitting shows an immediate pending state. While a
 * robot has an in-flight command, its card is marked busy and any further
 * click is intercepted: no duplicate command is sent, a toast explains why, and
 * the attempt is recorded so we can measure how often operators try to
 * resubmit (PRD requirements 3 and 6).
 */
export function RouteCommandPanel({ center }: Props) {
  const [blockedToast, setBlockedToast] = useState<string | null>(null);
  const toastTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    return () => {
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
    };
  }, []);

  function handleSubmit(robot: RobotRow, type: CommandType) {
    const result = center.submit(robot.target, type);
    if (!result.ok && result.blockedBy) {
      setBlockedToast(
        `${robot.robotName}: ${commandLabel(result.blockedBy.type)} is already ${statusLabel(
          result.blockedBy.status,
        ).toLowerCase()}. Duplicate blocked.`,
      );
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
      toastTimer.current = window.setTimeout(() => setBlockedToast(null), 4000);
    }
  }

  return (
    <section className="panel" aria-label="Route command panel">
      <div className="robot-grid">
        {ROBOTS.map((robot) => (
          <RobotCard
            key={robot.target.robotId}
            robot={robot}
            active={center.activeCommandFor(robot.target)}
            onSubmit={handleSubmit}
          />
        ))}
      </div>
      {blockedToast && (
        <div className="toast" role="alert" data-testid="blocked-toast">
          {blockedToast}
        </div>
      )}
    </section>
  );
}
