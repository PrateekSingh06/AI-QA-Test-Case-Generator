import React from "react";

function formatTimestamp(isoString) {
  if (!isoString) return "";
  try {
    return new Date(isoString).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return isoString;
  }
}

export default function HistorySidebar({
  runs,
  activeRunId,
  loading,
  onSelectRun,
  onDeleteRun,
}) {
  return (
    <aside className="card sidebar" aria-label="Saved test suites">
      <div className="card-header">
        <div>
          <h2 className="card-title">Saved Suites</h2>
          <p className="card-subtitle">Stored locally in SQLite</p>
        </div>
        <span className="mini-pill" style={{ background: "#eef2ff", color: "#3730a3" }}>
          {runs.length}
        </span>
      </div>

      <div className="history-list">
        {loading && runs.length === 0 ? (
          <div className="empty-state" style={{ padding: "1.5rem 0.75rem" }}>
            Loading saved suites...
          </div>
        ) : runs.length === 0 ? (
          <div className="empty-state" style={{ padding: "1.5rem 0.75rem" }}>
            No generated suites yet. Enter a requirement to create your first suite.
          </div>
        ) : (
          runs.map((run) => {
            const isActive = run.id === activeRunId;
            return (
              <div
                key={run.id}
                className={`history-item ${isActive ? "active" : ""}`}
                onClick={() => onSelectRun(run.id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectRun(run.id);
                  }
                }}
              >
                <div className="history-top">
                  <span className="history-name">{run.project_name}</span>
                  <button
                    type="button"
                    className="btn btn-danger-ghost"
                    title="Delete suite"
                    aria-label={`Delete ${run.project_name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteRun(run.id, run.project_name);
                    }}
                  >
                    ✕
                  </button>
                </div>

                <div className="history-badges">
                  <span className="mini-pill badge-positive">+{run.positive_count}</span>
                  <span className="mini-pill badge-negative">-{run.negative_count}</span>
                  <span className="mini-pill badge-boundary">B:{run.boundary_count}</span>
                </div>

                <div className="history-meta">
                  <span>{run.total_cases} cases</span>
                  <span>{formatTimestamp(run.created_at)}</span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
