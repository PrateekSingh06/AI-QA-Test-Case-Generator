import React, { useState } from "react";

function CategoryBadge({ category }) {
  const cls =
    category === "Positive"
      ? "badge-positive"
      : category === "Negative"
      ? "badge-negative"
      : "badge-boundary";
  return <span className={`badge ${cls}`}>{category}</span>;
}

export default function TestCaseTable({
  testCases,
  onUpdateCase,
  onDeleteCase,
}) {
  const [editingCase, setEditingCase] = useState(null);
  const [editForm, setEditForm] = useState({
    scenario: "",
    stepsText: "",
    expected_result: "",
    priority: "Medium",
    category: "Positive",
    status: "Draft",
  });
  const [savingEdit, setSavingEdit] = useState(false);

  const openEditor = (tc) => {
    setEditingCase(tc);
    setEditForm({
      scenario: tc.scenario,
      stepsText: (tc.steps || []).join("\n"),
      expected_result: tc.expected_result,
      priority: tc.priority,
      category: tc.category,
      status: tc.status || "Draft",
    });
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!editingCase) return;
    setSavingEdit(true);
    try {
      await onUpdateCase(editingCase.id, {
        scenario: editForm.scenario,
        steps: editForm.stepsText,
        expected_result: editForm.expected_result,
        priority: editForm.priority,
        category: editForm.category,
        status: editForm.status,
      });
      setEditingCase(null);
    } finally {
      setSavingEdit(false);
    }
  };

  if (testCases.length === 0) {
    return (
      <div className="empty-state">
        <h3>No matching test cases</h3>
        <p>Try clearing your search query or switching category/priority filters.</p>
      </div>
    );
  }

  return (
    <>
      <div className="table-wrap">
        <table className="tc-table">
          <thead>
            <tr>
              <th>Test Case ID</th>
              <th>Type</th>
              <th>Test Scenario</th>
              <th>Test Steps</th>
              <th>Expected Result</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {testCases.map((tc) => (
              <tr key={tc.id}>
                <td>
                  <span className="tc-id">{tc.test_case_id}</span>
                </td>
                <td>
                  <CategoryBadge category={tc.category} />
                </td>
                <td style={{ minWidth: 200, fontWeight: 500 }}>{tc.scenario}</td>
                <td style={{ minWidth: 240 }}>
                  <ol className="steps-list">
                    {(tc.steps || []).map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </td>
                <td style={{ minWidth: 210, color: "var(--text-secondary)" }}>
                  {tc.expected_result}
                </td>
                <td>
                  <select
                    aria-label={`Priority for ${tc.test_case_id}`}
                    className={`inline-select badge-${tc.priority.toLowerCase()}`}
                    value={tc.priority}
                    onChange={(e) =>
                      onUpdateCase(tc.id, { priority: e.target.value })
                    }
                  >
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                    <option value="Low">Low</option>
                  </select>
                </td>
                <td>
                  <select
                    aria-label={`Status for ${tc.test_case_id}`}
                    className="inline-select"
                    value={tc.status || "Draft"}
                    onChange={(e) =>
                      onUpdateCase(tc.id, { status: e.target.value })
                    }
                  >
                    <option value="Draft">Draft</option>
                    <option value="Reviewed">Reviewed</option>
                    <option value="Approved">Approved</option>
                  </select>
                </td>
                <td>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn btn-ghost"
                      title="Edit test case"
                      onClick={() => openEditor(tc)}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger-ghost"
                      title="Delete test case"
                      onClick={() => onDeleteCase(tc.id)}
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {editingCase && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={`Edit ${editingCase.test_case_id}`}
        >
          <div className="modal-card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Edit {editingCase.test_case_id}</h3>
                <p className="card-subtitle">Changes save directly to SQLite</p>
              </div>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setEditingCase(null)}
              >
                ✕
              </button>
            </div>
            <form className="card-body" onSubmit={handleSaveEdit}>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="edit-cat">
                    Category
                  </label>
                  <select
                    id="edit-cat"
                    className="select"
                    value={editForm.category}
                    onChange={(e) =>
                      setEditForm({ ...editForm, category: e.target.value })
                    }
                  >
                    <option value="Positive">Positive</option>
                    <option value="Negative">Negative</option>
                    <option value="Boundary">Boundary</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="edit-prio">
                    Priority
                  </label>
                  <select
                    id="edit-prio"
                    className="select"
                    value={editForm.priority}
                    onChange={(e) =>
                      setEditForm({ ...editForm, priority: e.target.value })
                    }
                  >
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                    <option value="Low">Low</option>
                  </select>
                </div>
              </div>

              <div className="form-group" style={{ marginBottom: "0.9rem" }}>
                <label className="form-label" htmlFor="edit-scenario">
                  Test Scenario
                </label>
                <input
                  id="edit-scenario"
                  type="text"
                  className="input"
                  required
                  value={editForm.scenario}
                  onChange={(e) =>
                    setEditForm({ ...editForm, scenario: e.target.value })
                  }
                />
              </div>

              <div className="form-group" style={{ marginBottom: "0.9rem" }}>
                <label className="form-label" htmlFor="edit-steps">
                  Test Steps (one step per line)
                </label>
                <textarea
                  id="edit-steps"
                  className="textarea"
                  required
                  value={editForm.stepsText}
                  onChange={(e) =>
                    setEditForm({ ...editForm, stepsText: e.target.value })
                  }
                />
              </div>

              <div className="form-group" style={{ marginBottom: "1.1rem" }}>
                <label className="form-label" htmlFor="edit-expected">
                  Expected Result
                </label>
                <textarea
                  id="edit-expected"
                  className="textarea"
                  style={{ minHeight: 80 }}
                  required
                  value={editForm.expected_result}
                  onChange={(e) =>
                    setEditForm({ ...editForm, expected_result: e.target.value })
                  }
                />
              </div>

              <div className="form-actions" style={{ justifyContent: "flex-end" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setEditingCase(null)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={savingEdit}
                >
                  {savingEdit ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
