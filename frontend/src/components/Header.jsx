import React from "react";

export default function Header({ backendStatus, onNewSuite, onToggleHistory }) {
  const isOnline = backendStatus?.status === "ok";
  return (
    <header className="app-header">
      <div className="header-inner">
        <div className="brand">
          <div className="brand-icon" aria-hidden="true">
            QA
          </div>
          <div>
            <h1 className="brand-title">Spec2Test AI</h1>
            <p className="brand-subtitle">
              Automated Positive, Negative &amp; Boundary Test Case Studio
            </p>
          </div>
        </div>

        <div className="header-actions">
          <span className="status-pill" title="Flask + SQLite Backend Status">
            <span className={`status-dot ${isOnline ? "" : "offline"}`} />
            {isOnline ? "Flask + SQLite Connected" : "Backend Offline"}
          </span>
          <button
            type="button"
            className="btn btn-secondary mobile-only"
            onClick={onToggleHistory}
          >
            History
          </button>
          <button type="button" className="btn btn-primary" onClick={onNewSuite}>
            + New Requirement
          </button>
        </div>
      </div>
    </header>
  );
}
