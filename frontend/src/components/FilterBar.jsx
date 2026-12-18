import React from "react";

export default function FilterBar({
  summary,
  categoryFilter,
  onCategoryChange,
  priorityFilter,
  onPriorityChange,
  searchQuery,
  onSearchChange,
  filteredCount,
  onExportCsv,
  onExportExcel,
  isExporting,
}) {
  const counts = summary?.by_category || { Positive: 0, Negative: 0, Boundary: 0 };
  const total = summary?.total || 0;

  const tabs = [
    { key: "All", label: `All (${total})` },
    { key: "Positive", label: `Positive (${counts.Positive})` },
    { key: "Negative", label: `Negative (${counts.Negative})` },
    { key: "Boundary", label: `Boundary (${counts.Boundary})` },
  ];

  return (
    <div className="filter-bar">
      <div className="tabs" role="tablist" aria-label="Filter by test case type">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            role="tab"
            aria-selected={categoryFilter === tab.key}
            className={`tab-btn ${categoryFilter === tab.key ? "active" : ""}`}
            onClick={() => onCategoryChange(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="filter-controls">
        <input
          type="search"
          className="input search-input"
          placeholder="Search ID, scenario, steps..."
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          aria-label="Search test cases"
        />

        <select
          className="select"
          style={{ width: "auto" }}
          value={priorityFilter}
          onChange={(e) => onPriorityChange(e.target.value)}
          aria-label="Filter by priority"
        >
          <option value="All">All Priorities</option>
          <option value="High">High Priority</option>
          <option value="Medium">Medium Priority</option>
          <option value="Low">Low Priority</option>
        </select>

        <button
          type="button"
          className="btn btn-export-csv"
          disabled={filteredCount === 0 || isExporting}
          onClick={onExportCsv}
          title={`Download ${filteredCount} test cases as CSV`}
        >
          ⬇ CSV ({filteredCount})
        </button>

        <button
          type="button"
          className="btn btn-export-xlsx"
          disabled={filteredCount === 0 || isExporting}
          onClick={onExportExcel}
          title={`Download ${filteredCount} test cases as Excel (.xlsx)`}
        >
          ⬇ Excel (.xlsx)
        </button>
      </div>
    </div>
  );
}
