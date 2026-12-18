const API_BASE = import.meta?.env?.VITE_API_BASE_URL || "";

export class ApiError extends Error {
  constructor(message, status = 500, code = "API_ERROR", details = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  let response;
  try {
    response = await fetch(url, {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    });
  } catch (err) {
    throw new ApiError(
      "Unable to reach the Flask backend server. Make sure the backend is running on port 5000.",
      0,
      "NETWORK_ERROR"
    );
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const errObj = data?.error || {};
    throw new ApiError(
      errObj.message || `Request failed with status ${response.status}.`,
      response.status,
      errObj.code || "REQUEST_FAILED",
      errObj.details || null
    );
  }

  return data;
}

export const apiClient = {
  health() {
    return request("/api/health");
  },

  generateTestCases(payload) {
    return request("/api/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  listRuns() {
    return request("/api/runs");
  },

  getRun(runId) {
    return request(`/api/runs/${runId}`);
  },

  deleteRun(runId) {
    return request(`/api/runs/${runId}`, { method: "DELETE" });
  },

  updateTestCase(caseId, updates) {
    return request(`/api/test-cases/${caseId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    });
  },

  deleteTestCase(caseId) {
    return request(`/api/test-cases/${caseId}`, { method: "DELETE" });
  },

  async downloadExport(runId, format, filters = {}) {
    const params = new URLSearchParams({ format });
    if (filters.category && filters.category !== "All") {
      params.set("category", filters.category);
    }
    if (filters.priority && filters.priority !== "All") {
      params.set("priority", filters.priority);
    }
    if (filters.search && filters.search.trim()) {
      params.set("search", filters.search.trim());
    }

    const url = `${API_BASE}/api/runs/${runId}/export?${params.toString()}`;
    let response;
    try {
      response = await fetch(url);
    } catch {
      throw new ApiError(
        "Failed to connect to server while downloading export.",
        0,
        "NETWORK_ERROR"
      );
    }

    if (!response.ok) {
      let message = `Export failed with status ${response.status}.`;
      try {
        const errData = await response.json();
        if (errData?.error?.message) {
          message = errData.error.message;
        }
      } catch {
        // ignore JSON parse failure on non-JSON error
      }
      throw new ApiError(message, response.status, "EXPORT_ERROR");
    }

    const blob = await response.blob();
    const disposition = response.headers.get("content-disposition") || "";
    const match = disposition.match(/filename\*?=(?:UTF-8'')?\"?([^\";]+)\"?/i);
    const filename = match ? match[1] : `test_cases_run_${runId}.${format}`;

    const blobUrl = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(blobUrl);
  },
};
