import {
  type Command,
  commandLabel,
  isActive,
} from "../domain/commandTypes";
import { ROBOTS } from "../data/fixtures";
import { targetKey } from "../domain/commandTypes";
import { CommandStatusBadge } from "./CommandStatusBadge";
import { FailureDetails } from "./FailureDetails";

interface Props {
  commands: Command[];
}

const ROBOT_BY_KEY = new Map(ROBOTS.map((r) => [targetKey(r.target), r]));

function formatTime(ms: number): string {
  return new Date(ms).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function elapsed(command: Command): string | null {
  if (!command.terminalAt) return null;
  const seconds = (command.terminalAt - command.createdAt) / 1000;
  return `${seconds.toFixed(1)}s`;
}

/**
 * The command history / activity feed. Results stay visible after completion so
 * an operator always sees the outcome of their last command (PRD requirement 5).
 */
export function CommandHistory({ commands }: Props) {
  if (commands.length === 0) {
    return (
      <div className="history history--empty">
        <p>No commands yet. Issue a command to see its live status here.</p>
      </div>
    );
  }

  return (
    <ul className="history" aria-live="polite" aria-label="Command history">
      {commands.map((command) => {
        const robot = ROBOT_BY_KEY.get(targetKey(command.target));
        const took = elapsed(command);
        return (
          <li
            key={command.id}
            className={`history__item${isActive(command.status) ? " history__item--active" : ""}`}
            data-testid="history-item"
            data-status={command.status}
          >
            <div className="history__row">
              <div className="history__headline">
                <span className="history__command">{commandLabel(command.type)}</span>
                <span className="history__target">
                  {robot ? `${robot.robotName} · ${robot.routeName}` : command.target.robotId}
                </span>
              </div>
              <CommandStatusBadge status={command.status} />
            </div>
            <div className="history__meta">
              <span>Submitted {formatTime(command.createdAt)}</span>
              {took && <span>· settled in {took}</span>}
              <span className="history__ref">· ref {command.referenceId}</span>
            </div>
            <FailureDetails command={command} />
          </li>
        );
      })}
    </ul>
  );
}
