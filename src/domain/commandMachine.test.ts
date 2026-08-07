import { describe, expect, it } from "vitest";
import { applyTransition, canTransition } from "./commandMachine";
import { type Command } from "./commandTypes";

function baseCommand(overrides: Partial<Command> = {}): Command {
  return {
    id: "cmd_1",
    type: "reroute",
    target: { fleetId: "f", routeId: "r", robotId: "R-1" },
    status: "queued",
    referenceId: "ABC123",
    createdAt: 1000,
    updatedAt: 1000,
    ...overrides,
  };
}

describe("canTransition", () => {
  it("allows the happy path", () => {
    expect(canTransition("queued", "processing")).toBe(true);
    expect(canTransition("processing", "confirmed")).toBe(true);
    expect(canTransition("processing", "failed")).toBe(true);
  });

  it("allows a queued command to fail or confirm directly", () => {
    expect(canTransition("queued", "failed")).toBe(true);
    expect(canTransition("queued", "confirmed")).toBe(true);
  });

  it("rejects transitions out of terminal states", () => {
    expect(canTransition("confirmed", "failed")).toBe(false);
    expect(canTransition("confirmed", "processing")).toBe(false);
    expect(canTransition("failed", "confirmed")).toBe(false);
  });

  it("rejects moving backwards", () => {
    expect(canTransition("processing", "queued")).toBe(false);
  });
});

describe("applyTransition", () => {
  it("advances status and stamps updatedAt", () => {
    const next = applyTransition(baseCommand(), { to: "processing", at: 1500 });
    expect(next.status).toBe("processing");
    expect(next.updatedAt).toBe(1500);
    expect(next.terminalAt).toBeUndefined();
  });

  it("stamps terminalAt when reaching a terminal state", () => {
    const processing = applyTransition(baseCommand(), { to: "processing", at: 1500 });
    const confirmed = applyTransition(processing, { to: "confirmed", at: 2200 });
    expect(confirmed.status).toBe("confirmed");
    expect(confirmed.terminalAt).toBe(2200);
  });

  it("attaches a failure reason when failing", () => {
    const failed = applyTransition(baseCommand(), {
      to: "failed",
      at: 1800,
      failure: { code: "ROBOT_OFFLINE", reason: "offline", guidance: "retry" },
    });
    expect(failed.status).toBe("failed");
    expect(failed.failure?.code).toBe("ROBOT_OFFLINE");
    expect(failed.terminalAt).toBe(1800);
  });

  it("throws on an illegal transition", () => {
    const confirmed = applyTransition(
      applyTransition(baseCommand(), { to: "processing", at: 1500 }),
      { to: "confirmed", at: 2000 },
    );
    expect(() => applyTransition(confirmed, { to: "failed", at: 2500 })).toThrow(
      /Illegal command transition/,
    );
  });

  it("requires a failure reason when transitioning to failed", () => {
    expect(() => applyTransition(baseCommand(), { to: "failed", at: 1800 })).toThrow(
      /requires a failure reason/,
    );
  });

  it("does not mutate the input command", () => {
    const command = baseCommand();
    applyTransition(command, { to: "processing", at: 1500 });
    expect(command.status).toBe("queued");
    expect(command.updatedAt).toBe(1000);
  });
});
