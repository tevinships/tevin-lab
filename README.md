# FleetOps Operator Console

Operator UI that gives **real-time route-command status feedback** so dispatchers
always know whether a command is queued, processing, confirmed, or failed —
implementing [PRD-10](https://app.dev.notion.com/p/3b5dd21579b281ab8bbff1acd7669072).

## Why

Operators issuing route commands previously had no feedback on a command's
progress. That uncertainty led to duplicate submissions and a worse *perceived*
latency. This app introduces a small, legible command lifecycle and surfaces it
live in the UI.

```
queued ──▶ processing ──▶ confirmed
                       └─▶ failed
```

## What it does

- **Immediate pending state.** Submitting a command shows `Queued` right away.
- **Live terminal state.** The command moves to `Confirmed` or `Failed` without
  a page refresh, driven by a subscription to the (simulated) backend.
- **Duplicate prevention + instrumentation.** While a robot has an in-flight
  command, further submissions for that robot are blocked, surfaced with a
  toast, and counted as duplicate attempts.
- **Actionable failures.** Failures show an operator-friendly reason, a
  reference id, a failure code, and next-step guidance (retry vs. contact
  support).
- **Metrics.** Duplicate blocks, time-to-confirm / time-to-fail, and failure
  rate are tracked and shown in a live panel.

## Architecture

| Layer | File | Responsibility |
| --- | --- | --- |
| Status model | `src/domain/commandTypes.ts` | Types, labels, target keys |
| State machine | `src/domain/commandMachine.ts` | Legal transitions |
| Simulated backend | `src/services/commandService.ts` | Emits lifecycle events over time |
| Instrumentation | `src/metrics/metrics.ts` | Aggregates the PRD metrics |
| Orchestration | `src/hooks/useCommandCenter.ts` | Ties service + state + dedup + metrics |
| UI | `src/components/*` | Console, status badges, history, failures, metrics |

The backend is simulated: `commandService` accepts a submission, returns a
`queued` command synchronously, then pushes `processing` and a terminal update
to subscribers. Its scheduler, RNG, and clock are injectable so tests are fully
deterministic.

## Develop

```bash
npm install
npm run dev         # start the Vite dev server
npm run typecheck   # tsc project references, no emit
npm test            # vitest (domain, service, metrics, integration)
npm run build       # type-check + production build
```
