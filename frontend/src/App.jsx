import React, { useEffect, useMemo, useRef, useState } from "react";
import { apiClient } from "./api/client.js";
import Header from "./components/Header.jsx";
import ErrorBanner from "./components/ErrorBanner.jsx";
import HistorySidebar from "./components/HistorySidebar.jsx";
import RequirementForm from "./components/RequirementForm.jsx";
import DashboardStats from "./components/DashboardStats.jsx";
import FilterBar from "./components/FilterBar.jsx";
import TestCaseTable from "./components/TestCaseTable.jsx";

export default function App() {
  const [backendStatus, setBackendStatus] = useState(null);
  const [runs, setRuns] = useState([]);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [activeSuite, setActiveSuite] = useState(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [banner, setBanner] = useState(null);
  const [showMobileHistory, setShowMobileHistory] = useState(true);

  const [categoryFilter, setCategoryFilter] = useState("All");
  const [priorityFilter, setPriorityFilter] = useState("All");
  const [searchQuery, setSearchQuery] = useState("");

  const formRef = useRef(null);

  const loadInitialData = async () => {
    setLoadingRuns(true);
    try {
      const [health, runsData] = await Promise.all([
        apiClient.health(),
        apiClient.listRuns(),
      ]);
      setBackendStatus(health);
      const savedRuns = runsData.runs || [];
      setRuns(savedRuns);
      if (savedRuns.length > 0) {
        const latest = await apiClient.getRun(savedRuns[0].id);
        setActiveSuite(latest);
      }
    } catch (err) {
      setBanner({
        type: "error",
        title: "Connection Error",
        message: err.message,
      });
    } finally {
      setLoadingRuns(false);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const handleGenerate = async (payload) => {
    setIsGenerating(true);
    setBanner(null);
    try {
      const created = await apiClient.generateTestCases(payload);
      setActiveSuite(created);
      setCategoryFilter("All");
      setPriorityFilter("All");
      setSearchQuery("");
      const runsData = await apiClient.listRuns();
      setRuns(runsData.runs || []);
      setBanner({
        type: "success",
        message: `Generated ${created.test_cases.length} test cases for "${created.run.project_name}".`,
      });
    } catch (err) {
      setBanner({
        type: "error",
        title: "Generation Error",
        message: err.message,
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSelectRun = async (runId) => {
    setBanner(null);
    try {
      const suite = await apiClient.getRun(runId);
      setActiveSuite(suite);
      setCategoryFilter("All");
      setPriorityFilter("All");
      setSearchQuery("");
    } catch (err) {
      setBanner({
        type: "error",
        title: "Load Error",
        message: err.message,
      });
    }
  };

  const handleDeleteRun = async (runId, projectName) => {
    try {
      await apiClient.deleteRun(runId);
      const updatedRuns = runs.filter((r) => r.id !== runId);
      setRuns(updatedRuns);
      if (activeSuite?.run?.id === runId) {
        if (updatedRuns.length > 0) {
          const next = await apiClient.getRun(updatedRuns[0].id);
          setActiveSuite(next);
        } else {
          setActiveSuite(null);
        }
      }
      setBanner({
        type: "success",
        message: `Deleted suite "${projectName}".`,
      });
    } catch (err) {
      setBanner({
        type: "error",
        title: "Delete Failed",
        message: err.message,
      });
    }
  };

  const handleUpdateCase = async (caseId, updates) => {
    try {
      const res = await apiClient.updateTestCase(caseId, updates);
      setActiveSuite((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          test_cases: prev.test_cases.map((tc) =>
            tc.id === caseId ? res.test_case : tc
          ),
          summary: res.summary,
        };
      });
      const runsData = await apiClient.listRuns();
      setRuns(runsData.runs || []);
    } catch (err) {
      setBanner({
        type: "error",
        title: "Update Failed",
        message: err.message,
      });
      throw err;
    }
  };

  const handleDeleteCase = async (caseId) => {
    try {
      const res = await apiClient.deleteTestCase(caseId);
      setActiveSuite((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          test_cases: prev.test_cases.filter((tc) => tc.id !== caseId),
          summary: res.summary,
        };
      });
      const runsData = await apiClient.listRuns();
      setRuns(runsData.runs || []);
    } catch (err) {
      setBanner({
        type: "error",
        title: "Delete Failed",
        message: err.message,
      });
    }
  };

  const filteredCases = useMemo(() => {
    const list = activeSuite?.test_cases || [];
    const q = searchQuery.trim().toLowerCase();
    return list.filter((tc) => {
      if (categoryFilter !== "All" && tc.category !== categoryFilter) {
        return false;
      }
      if (priorityFilter !== "All" && tc.priority !== priorityFilter) {
        return false;
      }
      if (q) {
        const hay = `${tc.test_case_id} ${tc.scenario} ${tc.steps_text} ${tc.expected_result}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [activeSuite, categoryFilter, priorityFilter, searchQuery]);

  const handleExport = async (format) => {
    if (!activeSuite?.run?.id) return;
    setIsExporting(true);
    setBanner(null);
    try {
      await apiClient.downloadExport(activeSuite.run.id, format, {
        category: categoryFilter,
        priority: priorityFilter,
        search: searchQuery,
      });
      setBanner({
        type: "success",
        message: `Downloaded ${filteredCases.length} test cases in ${format.toUpperCase()} format.`,
      });
    } catch (err) {
      setBanner({
        type: "error",
        title: "Export Failed",
        message: err.message,
      });
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div>
      <Header
        backendStatus={backendStatus}
        onToggleHistory={() => setShowMobileHistory((v) => !v)}
        onNewSuite={() =>
          formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })
        }
      />

      <main className="app-shell">
        {showMobileHistory && (
          <HistorySidebar
            runs={runs}
            activeRunId={activeSuite?.run?.id}
            loading={loadingRuns}
            onSelectRun={handleSelectRun}
            onDeleteRun={handleDeleteRun}
          />
        )}

        <div className="main-column">
          <ErrorBanner banner={banner} onDismiss={() => setBanner(null)} />

          <RequirementForm
            onGenerate={handleGenerate}
            isGenerating={isGenerating}
            formRef={formRef}
          />

          {activeSuite && (
            <>
              <DashboardStats
                summary={activeSuite.summary}
                run={activeSuite.run}
              />

              <section className="card" aria-label="Generated test cases dashboard">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">{activeSuite.run.project_name}</h2>
                    <p className="card-subtitle">
                      Suite #{activeSuite.run.id} &bull; {activeSuite.summary.total} total test cases
                    </p>
                  </div>
                </div>

                <FilterBar
                  summary={activeSuite.summary}
                  categoryFilter={categoryFilter}
                  onCategoryChange={setCategoryFilter}
                  priorityFilter={priorityFilter}
                  onPriorityChange={setPriorityFilter}
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  filteredCount={filteredCases.length}
                  onExportCsv={() => handleExport("csv")}
                  onExportExcel={() => handleExport("xlsx")}
                  isExporting={isExporting}
                />

                <TestCaseTable
                  testCases={filteredCases}
                  onUpdateCase={handleUpdateCase}
                  onDeleteCase={handleDeleteCase}
                />
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
