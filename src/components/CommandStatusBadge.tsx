import { type CommandStatus, statusLabel } from "../domain/commandTypes";

const STATUS_GLYPH: Record<CommandStatus, string> = {
  queued: "◷",
  processing: "◐",
  confirmed: "✓",
  failed: "✕",
};

interface Props {
  status: CommandStatus;
  /** When true, a subtle animation communicates that work is in progress. */
  animated?: boolean;
}

/**
 * A colour- and icon-coded status chip. Colour alone is never the only signal
 * (there is also a glyph and text) so operators with colour-vision deficiency
 * can still distinguish states at a glance.
 */
export function CommandStatusBadge({ status, animated = true }: Props) {
  const active = status === "queued" || status === "processing";
  return (
    <span
      className={`status-badge status-badge--${status}${
        animated && active ? " status-badge--pulsing" : ""
      }`}
      data-status={status}
      role="status"
    >
      <span className="status-badge__glyph" aria-hidden="true">
        {STATUS_GLYPH[status]}
      </span>
      {statusLabel(status)}
    </span>
  );
}
