import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useCommandCenter } from "../hooks/useCommandCenter";
import { RouteCommandPanel } from "../components/RouteCommandPanel";
import { CommandHistory } from "../components/CommandHistory";
import { MetricsPanel } from "../components/MetricsPanel";
import {
  createCommandService,
  type Scheduler,
} from "../services/commandService";
import { createMetricsCollector } from "../metrics/metrics";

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
      if (guard++ > 1000) throw new Error("flush did not terminate");
      const task = this.tasks.shift()!;
      this.clock += task.ms;
      task.handler();
    }
  }
}

function renderHarness(scheduler: FakeScheduler, random: () => number) {
  const service = createCommandService({
    scheduler,
    now: scheduler.now,
    random,
    idFactory: (() => {
      let n = 0;
      return () => `cmd_00000${++n}`;
    })(),
  });
  const metrics = createMetricsCollector();

  function Harness() {
    const center = useCommandCenter({ service, metrics });
    return (
      <>
        <RouteCommandPanel center={center} />
        <MetricsPanel metrics={center.metrics} />
        <CommandHistory commands={center.commands} />
      </>
    );
  }

  return render(<Harness />);
}

function firstRobotCard() {
  return screen.getAllByTestId("robot-card")[0]!;
}

describe("command center integration", () => {
  it("shows an immediate pending state on submit", () => {
    const scheduler = new FakeScheduler();
    renderHarness(scheduler, () => 0.99);

    const card = firstRobotCard();
    fireEvent.click(within(card).getByText("Reroute"));

    // Immediately the card should reflect a queued (pending) state.
    expect(card.dataset.busy).toBe("true");
    expect(within(card).getByText("Queued")).toBeInTheDocument();
    // And a history item exists in a non-terminal state.
    const historyItem = screen.getByTestId("history-item");
    expect(historyItem.dataset.status).toBe("queued");
  });

  it("transitions to confirmed without a page refresh", () => {
    const scheduler = new FakeScheduler();
    renderHarness(scheduler, () => 0.99); // always confirm

    fireEvent.click(within(firstRobotCard()).getByText("Reroute"));
    act(() => scheduler.flushAll());

    const historyItem = screen.getByTestId("history-item");
    expect(historyItem.dataset.status).toBe("confirmed");
    // The history badge shows the confirmed terminal state.
    expect(within(historyItem).getByText("Confirmed")).toBeInTheDocument();
    // The robot returns to idle and is submittable again.
    expect(firstRobotCard().dataset.busy).toBe("false");
  });

  it("surfaces a failure with reason and next-step guidance", () => {
    const scheduler = new FakeScheduler();
    renderHarness(scheduler, () => 0.0); // always fail, first failure in catalog

    fireEvent.click(within(firstRobotCard()).getByText("Pause"));
    act(() => scheduler.flushAll());

    const historyItem = screen.getByTestId("history-item");
    expect(historyItem.dataset.status).toBe("failed");
    expect(
      within(historyItem).getByText(/never acknowledged the command/i),
    ).toBeInTheDocument();
    expect(within(historyItem).getByText(/safely retry/i)).toBeInTheDocument();
  });

  it("blocks duplicate submissions while a command is in flight and records the attempt", () => {
    const scheduler = new FakeScheduler();
    renderHarness(scheduler, () => 0.99);

    const card = firstRobotCard();
    fireEvent.click(within(card).getByText("Reroute"));
    // Attempt a duplicate while still queued/processing.
    fireEvent.click(within(card).getByText(/Pause/));

    // A toast explains the block.
    expect(screen.getByTestId("blocked-toast")).toBeInTheDocument();
    // Only one command exists in history (the duplicate was not submitted).
    expect(screen.getAllByTestId("history-item")).toHaveLength(1);
    // Metrics recorded the blocked duplicate.
    const metricsRegion = screen.getByLabelText("Command metrics");
    const dupCell = within(metricsRegion).getByText("Duplicates blocked").closest(".metrics__cell");
    expect(within(dupCell as HTMLElement).getByText("1")).toBeInTheDocument();
  });

  it("allows a fresh command once the previous one settles", () => {
    const scheduler = new FakeScheduler();
    renderHarness(scheduler, () => 0.99);

    const card = firstRobotCard();
    fireEvent.click(within(card).getByText("Reroute"));
    act(() => scheduler.flushAll());
    expect(card.dataset.busy).toBe("false");

    // Second command now goes through.
    fireEvent.click(within(card).getByText("Pause"));
    expect(card.dataset.busy).toBe("true");
    act(() => scheduler.flushAll());

    expect(screen.getAllByTestId("history-item")).toHaveLength(2);
  });
});
