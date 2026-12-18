import React, { useState } from "react";

const SAMPLE_PRESETS = [
  {
    label: "User Login & 2FA",
    project_name: "Customer Portal Authentication",
    module_type: "auth",
    requirement:
      "Users must be able to register and log in with a valid email address and a password between 8 and 20 characters containing uppercase, lowercase, and numbers. After 5 failed login attempts, the account must be temporarily locked for 15 minutes. Users can enable 2FA OTP verification and reset forgotten passwords via email link.",
  },
  {
    label: "E-Commerce Checkout",
    project_name: "Online Store Checkout Flow",
    module_type: "payment",
    requirement:
      "Customers can add 1 to 50 items per product to their shopping cart, apply a promo coupon code, and pay via credit card. Minimum order amount is $1 and maximum single transaction is $10000. Expired cards, declined payments, and negative quantities must be rejected cleanly without creating an order.",
  },
  {
    label: "Document Upload Portal",
    project_name: "KYC Document Uploader",
    module_type: "file_upload",
    requirement:
      "Verified applicants can upload up to 5 identity documents in PDF, PNG, or JPG format. Each file must be between 1 KB and 5 MB in size. Executable files, 0-byte empty files, and unsupported extensions must be rejected with descriptive error messages.",
  },
  {
    label: "REST API & Search",
    project_name: "Inventory Search REST API",
    module_type: "api",
    requirement:
      "Provide a REST API endpoint to search, filter, and paginate inventory items using keyword query, category filter, and limit between 1 and 100 items per page. Requests require a valid Bearer token and return structured JSON 400 or 401 errors for invalid payloads or expired tokens.",
  },
];

const CATEGORIES = ["Positive", "Negative", "Boundary"];

export default function RequirementForm({
  onGenerate,
  isGenerating,
  formRef,
}) {
  const [projectName, setProjectName] = useState("");
  const [moduleType, setModuleType] = useState("auto");
  const [requirement, setRequirement] = useState("");
  const [includeTypes, setIncludeTypes] = useState(CATEGORIES);
  const [maxPerCategory, setMaxPerCategory] = useState(5);
  const [fieldError, setFieldError] = useState("");

  const toggleCategory = (cat) => {
    setFieldError("");
    setIncludeTypes((prev) =>
      prev.includes(cat) ? prev.filter((item) => item !== cat) : [...prev, cat]
    );
  };

  const applyPreset = (preset) => {
    setProjectName(preset.project_name);
    setModuleType(preset.module_type);
    setRequirement(preset.requirement);
    setFieldError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = requirement.trim();
    if (trimmed.length < 10) {
      setFieldError("Please enter at least 10 characters describing your project requirement.");
      return;
    }
    if (includeTypes.length === 0) {
      setFieldError("Select at least one test category (Positive, Negative, or Boundary).");
      return;
    }
    setFieldError("");
    await onGenerate({
      project_name: projectName.trim(),
      requirement: trimmed,
      module_type: moduleType,
      include_types: includeTypes,
      max_per_category: Number(maxPerCategory),
    });
  };

  return (
    <section className="card" ref={formRef}>
      <div className="card-header">
        <div>
          <h2 className="card-title">Requirement Specification</h2>
          <p className="card-subtitle">
            Describe your feature, acceptance criteria, constraints, and edge rules
          </p>
        </div>
      </div>

      <form className="card-body" onSubmit={handleSubmit} noValidate>
        <div className="preset-row">
          <span className="preset-label">Quick samples:</span>
          {SAMPLE_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              className="preset-chip"
              onClick={() => applyPreset(preset)}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="form-grid">
          <div className="form-group">
            <label className="form-label" htmlFor="project-name-input">
              Project / Feature Name
              <span className="form-hint">Optional</span>
            </label>
            <input
              id="project-name-input"
              type="text"
              className="input"
              placeholder="e.g., User Authentication & Billing"
              maxLength={120}
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="module-type-select">
              Domain Focus
            </label>
            <select
              id="module-type-select"
              className="select"
              value={moduleType}
              onChange={(e) => setModuleType(e.target.value)}
            >
              <option value="auto">Auto-Detect from Requirement</option>
              <option value="auth">Authentication &amp; Access Control</option>
              <option value="form">Forms &amp; Input Validation</option>
              <option value="payment">Payments &amp; Billing</option>
              <option value="ecommerce">E-Commerce &amp; Cart</option>
              <option value="file_upload">File Upload &amp; Media</option>
              <option value="api">REST API &amp; Webhooks</option>
              <option value="search">Search, Filter &amp; Reports</option>
              <option value="crud">CRUD &amp; Data Management</option>
              <option value="workflow">Roles, Approvals &amp; Workflows</option>
            </select>
          </div>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="requirement-textarea">
            Project Requirement / User Story *
            <span className="form-hint">{requirement.length} / 10,000 chars</span>
          </label>
          <textarea
            id="requirement-textarea"
            className="textarea"
            placeholder="Describe what the system should do, validation rules, min/max limits, user roles, and error behaviors..."
            maxLength={10000}
            value={requirement}
            onChange={(e) => {
              setRequirement(e.target.value);
              if (fieldError) setFieldError("");
            }}
          />
          {fieldError && <span className="inline-error">{fieldError}</span>}
        </div>

        <div className="options-bar">
          <div className="checkbox-group" aria-label="Test case categories">
            {CATEGORIES.map((cat) => {
              const checked = includeTypes.includes(cat);
              return (
                <label
                  key={cat}
                  className={`check-pill ${checked ? "checked" : ""}`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleCategory(cat)}
                  />
                  {cat}
                </label>
              );
            })}
          </div>

          <div className="form-actions">
            <label className="form-hint" htmlFor="max-cases-select">
              Cases / category:
            </label>
            <select
              id="max-cases-select"
              className="select"
              style={{ width: "auto" }}
              value={maxPerCategory}
              onChange={(e) => setMaxPerCategory(Number(e.target.value))}
            >
              <option value={3}>Up to 3</option>
              <option value={5}>Up to 5</option>
              <option value={8}>Up to 8</option>
              <option value={10}>Up to 10</option>
            </select>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={isGenerating}
              onClick={() => {
                setProjectName("");
                setRequirement("");
                setModuleType("auto");
                setFieldError("");
              }}
            >
              Clear
            </button>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={isGenerating}
            >
              {isGenerating && <span className="spinner" aria-hidden="true" />}
              {isGenerating ? "Generating..." : "Generate Test Cases"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
