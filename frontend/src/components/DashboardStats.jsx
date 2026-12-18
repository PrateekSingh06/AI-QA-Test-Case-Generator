import React from "react";

export default function DashboardStats({ summary, run }) {
  if (!summary) return null;
  const { total, by_category: cat, by_priority: prio } = summary;

  return (
    <section aria-label="Test suite metrics">
      <div className="stats-grid">
        <div className="stat-card total">
          <span className="stat-label">Total Test Cases</span>
          <span className="stat-value">{total}</span>
          <span className="stat-sub">
            High: {prio.High} &bull; Med: {prio.Medium} &bull; Low: {prio.Low}
          </span>
        </div>

        <div className="stat-card positive">
          <span className="stat-label">Positive Cases</span>
          <span className="stat-value">{cat.Positive}</span>
          <span className="stat-sub">Happy path &amp; valid workflows</span>
        </div>

        <div className="stat-card negative">
          <span className="stat-label">Negative Cases</span>
          <span className="stat-value">{cat.Negative}</span>
          <span className="stat-sub">Error handling &amp; invalid input</span>
        </div>

        <div className="stat-card boundary">
          <span className="stat-label">Boundary Cases</span>
          <span className="stat-value">{cat.Boundary}</span>
          <span className="stat-sub">
            Engine: {run?.engine_used || "local-nlp"}
          </span>
        </div>
      </div>
    </section>
  );
}
