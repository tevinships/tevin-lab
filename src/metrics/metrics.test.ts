import { describe, expect, it } from "vitest";
import { createMetricsCollector } from "./metrics";

describe("metrics collector", () => {
  it("starts empty", () => {
    const m = createMetricsCollector();
    const snap = m.snapshot();
    expect(snap.submitted).toBe(0);
    expect(snap.failureRate).toBe(0);
    expect(snap.avgTimeToConfirmMs).toBeNull();
    expect(snap.avgTimeToFailMs).toBeNull();
  });

  it("counts submissions and duplicates", () => {
    const m = createMetricsCollector();
    m.record({ type: "submitted" });
    m.record({ type: "submitted" });
    m.record({ type: "duplicate_blocked" });
    const snap = m.snapshot();
    expect(snap.submitted).toBe(2);
    expect(snap.duplicatesBlocked).toBe(1);
  });

  it("computes failure rate over terminal commands only", () => {
    const m = createMetricsCollector();
    m.record({ type: "submitted" });
    m.record({ type: "submitted" });
    m.record({ type: "submitted" });
    m.record({ type: "confirmed", timeToTerminalMs: 1000 });
    m.record({ type: "confirmed", timeToTerminalMs: 3000 });
    m.record({ type: "failed", timeToTerminalMs: 2000, code: "ROUTE_BLOCKED" });
    const snap = m.snapshot();
    // 1 failed out of 3 terminal.
    expect(snap.failureRate).toBeCloseTo(1 / 3, 5);
    expect(snap.confirmed).toBe(2);
    expect(snap.failed).toBe(1);
  });

  it("averages time-to-terminal", () => {
    const m = createMetricsCollector();
    m.record({ type: "confirmed", timeToTerminalMs: 1000 });
    m.record({ type: "confirmed", timeToTerminalMs: 3000 });
    m.record({ type: "failed", timeToTerminalMs: 800, code: "ROBOT_OFFLINE" });
    const snap = m.snapshot();
    expect(snap.avgTimeToConfirmMs).toBe(2000);
    expect(snap.avgTimeToFailMs).toBe(800);
  });

  it("tallies failures by code", () => {
    const m = createMetricsCollector();
    m.record({ type: "failed", timeToTerminalMs: 800, code: "ROBOT_OFFLINE" });
    m.record({ type: "failed", timeToTerminalMs: 900, code: "ROBOT_OFFLINE" });
    m.record({ type: "failed", timeToTerminalMs: 700, code: "ROUTE_BLOCKED" });
    expect(m.snapshot().failuresByCode).toEqual({
      ROBOT_OFFLINE: 2,
      ROUTE_BLOCKED: 1,
    });
  });

  it("resets", () => {
    const m = createMetricsCollector();
    m.record({ type: "submitted" });
    m.record({ type: "failed", timeToTerminalMs: 700, code: "ROUTE_BLOCKED" });
    m.reset();
    const snap = m.snapshot();
    expect(snap.submitted).toBe(0);
    expect(snap.failed).toBe(0);
    expect(snap.failuresByCode).toEqual({});
  });
});
