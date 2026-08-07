import { describe, expect, it } from "vitest";
import {
  createCommandService,
  createReferenceId,
  type Scheduler,
} from "./commandService";
import { type Command, type RouteTarget } from "../domain/commandTypes";

/**
 * A deterministic scheduler + clock. Each scheduled task advances the clock by
 * its delay when it runs, and `flushAll` drains tasks (including ones scheduled
 * while draining) in FIFO order.
 */
class FakeScheduler implements Scheduler {
  private tasks: Array<{ handler: () => void; ms: number }> = [];
  public clock = 0;

  setTimeout(handler: () => void, ms: number): void {
    this.tasks.push({ handler, ms });
  }

  now = (): number => this.clock;

  flushAll(): void {
    let guard = 0;
    while (this.tasks.length > 0) {
      if (guard++ > 1000) throw new Error("scheduler flush did not terminate");
      const task = this.tasks.shift()!;
      this.clock += task.ms;
      task.handler();
    }
  }
}

const TARGET: RouteTarget = { fleetId: "f", routeId: "r", robotId: "R-1" };

describe("createReferenceId", () => {
  it("derives a short uppercase reference from the id", () => {
    expect(createReferenceId("cmd_abcdef123456")).toBe("123456");
  });
});

describe("command service", () => {
  it("returns a queued command synchronously", () => {
    const scheduler = new FakeScheduler();
    const service = createCommandService({
      scheduler,
      now: scheduler.now,
      idFactory: () => "cmd_000001",
    });
    const command = service.submit(TARGET, "reroute");
    expect(command.status).toBe("queued");
    expect(command.referenceId).toBe("000001");
    expect(command.createdAt).toBe(0);
  });

  it("emits processing then confirmed on the happy path", () => {
    const scheduler = new FakeScheduler();
    const service = createCommandService({
      scheduler,
      now: scheduler.now,
      random: () => 0.99, // never below failureRate -> always confirm
      idFactory: () => "cmd_000002",
      queueDelayMs: 600,
      processingDelayMs: 1500,
    });

    const updates: Command[] = [];
    service.subscribe((c) => updates.push(c));
    service.submit(TARGET, "reroute");
    scheduler.flushAll();

    expect(updates.map((u) => u.status)).toEqual(["processing", "confirmed"]);
    const confirmed = updates[1]!;
    expect(confirmed.terminalAt).toBe(2100);
    expect(confirmed.createdAt).toBe(0);
  });

  it("emits a failure with reason and guidance when the RNG says so", () => {
    const scheduler = new FakeScheduler();
    const service = createCommandService({
      scheduler,
      now: scheduler.now,
      random: () => 0.0, // below failureRate -> fail, and picks first failure
      idFactory: () => "cmd_000003",
      failureRate: 0.25,
    });

    const updates: Command[] = [];
    service.subscribe((c) => updates.push(c));
    service.submit(TARGET, "pause");
    scheduler.flushAll();

    const terminal = updates.at(-1)!;
    expect(terminal.status).toBe("failed");
    expect(terminal.failure).toBeDefined();
    expect(terminal.failure?.code).toBe("ROBOT_OFFLINE");
    expect(terminal.failure?.guidance).toBe("retry");
  });

  it("stops notifying after unsubscribe", () => {
    const scheduler = new FakeScheduler();
    const service = createCommandService({
      scheduler,
      now: scheduler.now,
      random: () => 0.99,
      idFactory: () => "cmd_000004",
    });

    const updates: Command[] = [];
    const unsubscribe = service.subscribe((c) => updates.push(c));
    service.submit(TARGET, "resume");
    unsubscribe();
    scheduler.flushAll();

    expect(updates).toHaveLength(0);
  });
});
