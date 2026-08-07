import { useCommandCenter } from "./hooks/useCommandCenter";
import { RouteCommandPanel } from "./components/RouteCommandPanel";
import { CommandHistory } from "./components/CommandHistory";
import { MetricsPanel } from "./components/MetricsPanel";
import "./App.css";

export default function App() {
  const center = useCommandCenter();

  return (
    <div className="app">
      <header className="app__header">
        <div>
          <h1 className="app__title">FleetOps Operator Console</h1>
          <p className="app__subtitle">
            Real-time route command status · queued → processing → confirmed / failed
          </p>
        </div>
        <span className="app__badge">PRD-10</span>
      </header>

      <main className="app__main">
        <div className="app__left">
          <h2 className="section-title">Issue route commands</h2>
          <RouteCommandPanel center={center} />
        </div>
        <aside className="app__right">
          <h2 className="section-title">Live metrics</h2>
          <MetricsPanel metrics={center.metrics} />
          <h2 className="section-title section-title--spaced">Command activity</h2>
          <CommandHistory commands={center.commands} />
        </aside>
      </main>
    </div>
  );
}
