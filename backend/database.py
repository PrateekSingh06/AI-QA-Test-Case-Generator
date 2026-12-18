import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .validators import NotFoundError


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection with foreign keys enabled and row factory set."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Create database schema if it does not exist yet."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS generation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT NOT NULL,
                requirement TEXT NOT NULL,
                module_type TEXT NOT NULL DEFAULT 'auto',
                engine_used TEXT NOT NULL DEFAULT 'local-nlp',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS test_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                test_case_id TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('Positive', 'Negative', 'Boundary')),
                scenario TEXT NOT NULL,
                steps TEXT NOT NULL,
                expected_result TEXT NOT NULL,
                priority TEXT NOT NULL CHECK(priority IN ('High', 'Medium', 'Low')),
                status TEXT NOT NULL DEFAULT 'Draft' CHECK(status IN ('Draft', 'Reviewed', 'Approved')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES generation_runs(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_test_cases_run_id ON test_cases(run_id);
            CREATE INDEX IF NOT EXISTS idx_test_cases_category ON test_cases(category);
            """
        )


def _serialize_test_case(row: sqlite3.Row) -> dict[str, Any]:
    raw_steps = row["steps"]
    try:
        steps_list = json.loads(raw_steps)
        if not isinstance(steps_list, list):
            steps_list = [str(raw_steps)]
    except (json.JSONDecodeError, TypeError):
        steps_list = [line.strip() for line in str(raw_steps).splitlines() if line.strip()]

    return {
        "id": row["id"],
        "run_id": row["run_id"],
        "test_case_id": row["test_case_id"],
        "category": row["category"],
        "scenario": row["scenario"],
        "steps": steps_list,
        "steps_text": "\n".join(f"{idx + 1}. {step}" for idx, step in enumerate(steps_list)),
        "expected_result": row["expected_result"],
        "priority": row["priority"],
        "status": row["status"],
        "created_at": row["created_at"],
    }


def compute_summary(test_cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute category and priority counts for dashboard display."""
    by_category = {"Positive": 0, "Negative": 0, "Boundary": 0}
    by_priority = {"High": 0, "Medium": 0, "Low": 0}
    for case in test_cases:
        cat = case.get("category")
        prio = case.get("priority")
        if cat in by_category:
            by_category[cat] += 1
        if prio in by_priority:
            by_priority[prio] += 1
    return {
        "total": len(test_cases),
        "by_category": by_category,
        "by_priority": by_priority,
    }


def create_run_with_test_cases(
    db_path: str,
    project_name: str,
    requirement: str,
    module_type: str,
    engine_used: str,
    generated_cases: list[dict[str, Any]],
) -> dict[str, Any]:
    """Persist a generation run and its test cases atomically."""
    now = _utc_now_iso()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO generation_runs (project_name, requirement, module_type, engine_used, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_name, requirement, module_type, engine_used, now),
        )
        run_id = cursor.lastrowid

        for case in generated_cases:
            conn.execute(
                """
                INSERT INTO test_cases (
                    run_id, test_case_id, category, scenario, steps,
                    expected_result, priority, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    case["test_case_id"],
                    case["category"],
                    case["scenario"],
                    json.dumps(case["steps"]),
                    case["expected_result"],
                    case["priority"],
                    case.get("status", "Draft"),
                    now,
                ),
            )

    return get_run_with_test_cases(db_path, int(run_id))


def list_runs(db_path: str, limit: int = 50) -> list[dict[str, Any]]:
    """Return recent generation runs with aggregated test case counts."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                r.id,
                r.project_name,
                r.requirement,
                r.module_type,
                r.engine_used,
                r.created_at,
                COUNT(tc.id) AS total_cases,
                SUM(CASE WHEN tc.category = 'Positive' THEN 1 ELSE 0 END) AS positive_count,
                SUM(CASE WHEN tc.category = 'Negative' THEN 1 ELSE 0 END) AS negative_count,
                SUM(CASE WHEN tc.category = 'Boundary' THEN 1 ELSE 0 END) AS boundary_count
            FROM generation_runs r
            LEFT JOIN test_cases tc ON tc.run_id = r.id
            GROUP BY r.id
            ORDER BY r.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "project_name": row["project_name"],
            "requirement": row["requirement"],
            "module_type": row["module_type"],
            "engine_used": row["engine_used"],
            "created_at": row["created_at"],
            "total_cases": row["total_cases"] or 0,
            "positive_count": row["positive_count"] or 0,
            "negative_count": row["negative_count"] or 0,
            "boundary_count": row["boundary_count"] or 0,
        }
        for row in rows
    ]


def get_run_with_test_cases(db_path: str, run_id: int) -> dict[str, Any]:
    """Return a single generation run along with its test cases and summary."""
    with get_connection(db_path) as conn:
        run_row = conn.execute(
            """
            SELECT id, project_name, requirement, module_type, engine_used, created_at
            FROM generation_runs
            WHERE id = ?
            """,
            (run_id,),
        ).fetchone()
        if run_row is None:
            raise NotFoundError(f"Generation run #{run_id} was not found.")

        case_rows = conn.execute(
            """
            SELECT id, run_id, test_case_id, category, scenario, steps,
                   expected_result, priority, status, created_at
            FROM test_cases
            WHERE run_id = ?
            ORDER BY id ASC
            """,
            (run_id,),
        ).fetchall()

    test_cases = [_serialize_test_case(row) for row in case_rows]
    return {
        "run": {
            "id": run_row["id"],
            "project_name": run_row["project_name"],
            "requirement": run_row["requirement"],
            "module_type": run_row["module_type"],
            "engine_used": run_row["engine_used"],
            "created_at": run_row["created_at"],
        },
        "test_cases": test_cases,
        "summary": compute_summary(test_cases),
    }


def delete_run(db_path: str, run_id: int) -> None:
    """Delete a generation run and all associated test cases."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM generation_runs WHERE id = ?", (run_id,))
        if cursor.rowcount == 0:
            raise NotFoundError(f"Generation run #{run_id} was not found.")


def update_test_case(db_path: str, case_id: int, updates: dict[str, Any]) -> dict[str, Any]:
    """Update fields on an existing test case and return the updated record."""
    allowed_columns = ("scenario", "steps", "expected_result", "priority", "category", "status")
    assignments: list[str] = []
    values: list[Any] = []

    for col in allowed_columns:
        if col in updates:
            assignments.append(f"{col} = ?")
            val = json.dumps(updates[col]) if col == "steps" else updates[col]
            values.append(val)

    values.append(case_id)

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            f"UPDATE test_cases SET {', '.join(assignments)} WHERE id = ?",
            values,
        )
        if cursor.rowcount == 0:
            raise NotFoundError(f"Test case #{case_id} was not found.")

        row = conn.execute(
            """
            SELECT id, run_id, test_case_id, category, scenario, steps,
                   expected_result, priority, status, created_at
            FROM test_cases
            WHERE id = ?
            """,
            (case_id,),
        ).fetchone()

    return _serialize_test_case(row)


def delete_test_case(db_path: str, case_id: int) -> int:
    """Delete an individual test case and return its parent run_id."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT run_id FROM test_cases WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Test case #{case_id} was not found.")
        conn.execute("DELETE FROM test_cases WHERE id = ?", (case_id,))
        return int(row["run_id"])
