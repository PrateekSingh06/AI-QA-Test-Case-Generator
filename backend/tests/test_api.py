import csv
import io
from pathlib import Path

import openpyxl
import pytest

from backend.app import create_app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_suite.db"
    app = create_app({"TESTING": True, "DB_PATH": str(db_file)})
    with app.test_client() as test_client:
        yield test_client


def test_health_check(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["database"] == "sqlite"


def test_frontend_entry_serves_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Spec2Test AI" in res.data


def test_generate_validation_errors(client):
    # Empty / too short requirement
    res = client.post("/api/generate", json={"requirement": "short"})
    assert res.status_code == 400
    err = res.get_json()["error"]
    assert err["code"] == "VALIDATION_ERROR"

    # Invalid JSON
    res = client.post("/api/generate", data="not-json", content_type="application/json")
    assert res.status_code == 400

    # Empty include_types
    res = client.post(
        "/api/generate",
        json={
            "requirement": "Users can log in with email and password.",
            "include_types": [],
        },
    )
    assert res.status_code == 400


def test_generate_positive_negative_boundary_and_persist(client):
    payload = {
        "project_name": "Auth Portal",
        "requirement": (
            "Users must log in with email and password between 8 and 20 characters. "
            "After 5 failed login attempts, lock the account for 15 minutes."
        ),
        "module_type": "auth",
        "include_types": ["Positive", "Negative", "Boundary"],
        "max_per_category": 4,
    }
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 201
    data = res.get_json()

    assert data["run"]["project_name"] == "Auth Portal"
    cases = data["test_cases"]
    assert len(cases) >= 6

    categories = {tc["category"] for tc in cases}
    assert categories == {"Positive", "Negative", "Boundary"}

    # Verify required fields and sequential TC-001 IDs
    for idx, tc in enumerate(cases, start=1):
        assert tc["test_case_id"] == f"TC-{idx:03d}"
        assert tc["scenario"]
        assert isinstance(tc["steps"], list) and len(tc["steps"]) >= 2
        assert tc["expected_result"]
        assert tc["priority"] in ("High", "Medium", "Low")

    # Verify extracted numeric constraints appear in boundary test cases
    boundary_text = " ".join(tc["scenario"] for tc in cases if tc["category"] == "Boundary")
    assert "8" in boundary_text and "20" in boundary_text

    # Verify runs list & get run from SQLite
    runs_res = client.get("/api/runs")
    assert runs_res.status_code == 200
    runs = runs_res.get_json()["runs"]
    assert len(runs) == 1
    assert runs[0]["id"] == data["run"]["id"]

    # Update & delete test case
    first_case_id = cases[0]["id"]
    patch_res = client.patch(
        f"/api/test-cases/{first_case_id}",
        json={"priority": "Low", "status": "Approved"},
    )
    assert patch_res.status_code == 200
    assert patch_res.get_json()["test_case"]["priority"] == "Low"
    assert patch_res.get_json()["test_case"]["status"] == "Approved"

    # CSV Export
    csv_res = client.get(f"/api/runs/{data['run']['id']}/export?format=csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    decoded_csv = csv_res.data.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(decoded_csv)))
    assert rows[0] == [
        "Test Case ID",
        "Category",
        "Test Scenario",
        "Test Steps",
        "Expected Result",
        "Priority",
        "Status",
    ]
    assert len(rows) == len(cases) + 1

    # Filtered CSV Export (Boundary only)
    filtered_csv_res = client.get(
        f"/api/runs/{data['run']['id']}/export?format=csv&category=Boundary"
    )
    assert filtered_csv_res.status_code == 200
    filtered_rows = list(csv.reader(io.StringIO(filtered_csv_res.data.decode("utf-8-sig"))))
    assert all(r[1] == "Boundary" for r in filtered_rows[1:])

    # Excel Export
    xlsx_res = client.get(f"/api/runs/{data['run']['id']}/export?format=xlsx")
    assert xlsx_res.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.data))
    assert "Test Cases" in wb.sheetnames
    assert "Summary" in wb.sheetnames
    ws = wb["Test Cases"]
    assert ws.cell(row=4, column=1).value == "Test Case ID"
    assert ws.cell(row=5, column=1).value == "TC-001"

    # Delete run
    del_res = client.delete(f"/api/runs/{data['run']['id']}")
    assert del_res.status_code == 200
    missing_res = client.get(f"/api/runs/{data['run']['id']}")
    assert missing_res.status_code == 404
