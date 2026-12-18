import re
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from .config import Config
from .database import (
    compute_summary,
    create_run_with_test_cases,
    delete_run,
    delete_test_case,
    get_run_with_test_cases,
    init_db,
    list_runs,
    update_test_case,
)
from .exporter import export_to_csv, export_to_excel, filter_test_cases
from .generator import generate_test_cases
from .validators import (
    AppError,
    ValidationError,
    validate_generate_payload,
    validate_test_case_update,
)


def _safe_filename(name: str, ext: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip()).strip("_").lower()
    if not slug:
        slug = "test_cases"
    return f"{slug[:50]}_test_cases.{ext}"


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Flask application factory."""
    app = Flask(__name__, static_folder=None)
    app.config["DB_PATH"] = Config.DB_PATH
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB JSON guard

    if test_config:
        app.config.update(test_config)

    CORS(app, resources={r"/api/*": {"origins": Config.CORS_ORIGINS}})
    init_db(app.config["DB_PATH"])

    # -------------------- Global Error Handlers --------------------
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return jsonify(err.to_dict()), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": {
                            "code": err.name.upper().replace(" ", "_"),
                            "message": err.description or "Request failed.",
                        }
                    }
                ),
                err.code or 500,
            )
        return err

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled server error: %s", err)
        return (
            jsonify(
                {
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected server error occurred. Please try again.",
                    }
                }
            ),
            500,
        )

    # -------------------- API Routes --------------------
    @app.get("/api/health")
    def health_check():
        return jsonify(
            {
                "status": "ok",
                "database": "sqlite",
                "ai_engines": {
                    "local": True,
                    "openai_configured": bool(Config.OPENAI_API_KEY),
                    "ollama_url": Config.OLLAMA_URL,
                },
            }
        )

    @app.post("/api/generate")
    def api_generate():
        payload = request.get_json(silent=True)
        if payload is None:
            raise ValidationError("Request body must be valid JSON.")

        cleaned = validate_generate_payload(payload)
        cases, engine_used = generate_test_cases(
            project_name=cleaned["project_name"],
            requirement=cleaned["requirement"],
            module_type=cleaned["module_type"],
            include_types=cleaned["include_types"],
            max_per_category=cleaned["max_per_category"],
            provider=cleaned["provider"],
        )
        result = create_run_with_test_cases(
            db_path=app.config["DB_PATH"],
            project_name=cleaned["project_name"],
            requirement=cleaned["requirement"],
            module_type=cleaned["module_type"],
            engine_used=engine_used,
            generated_cases=cases,
        )
        return jsonify(result), 201

    @app.get("/api/runs")
    def api_list_runs():
        runs = list_runs(app.config["DB_PATH"])
        return jsonify({"runs": runs})

    @app.get("/api/runs/<int:run_id>")
    def api_get_run(run_id: int):
        result = get_run_with_test_cases(app.config["DB_PATH"], run_id)
        return jsonify(result)

    @app.delete("/api/runs/<int:run_id>")
    def api_delete_run(run_id: int):
        delete_run(app.config["DB_PATH"], run_id)
        return jsonify({"deleted": True, "run_id": run_id})

    @app.patch("/api/test-cases/<int:case_id>")
    def api_update_test_case(case_id: int):
        payload = request.get_json(silent=True)
        if payload is None:
            raise ValidationError("Request body must be valid JSON.")
        updates = validate_test_case_update(payload)
        updated = update_test_case(app.config["DB_PATH"], case_id, updates)
        parent = get_run_with_test_cases(app.config["DB_PATH"], updated["run_id"])
        return jsonify({"test_case": updated, "summary": parent["summary"]})

    @app.delete("/api/test-cases/<int:case_id>")
    def api_delete_test_case(case_id: int):
        run_id = delete_test_case(app.config["DB_PATH"], case_id)
        parent = get_run_with_test_cases(app.config["DB_PATH"], run_id)
        return jsonify({"deleted": True, "id": case_id, "summary": parent["summary"]})

    @app.get("/api/runs/<int:run_id>/export")
    def api_export_run(run_id: int):
        fmt = request.args.get("format", "csv").strip().lower()
        if fmt not in ("csv", "xlsx", "excel"):
            raise ValidationError("Export format must be 'csv' or 'xlsx'.")

        category = request.args.get("category")
        priority = request.args.get("priority")
        search = request.args.get("search")

        data = get_run_with_test_cases(app.config["DB_PATH"], run_id)
        cases = filter_test_cases(
            data["test_cases"],
            category=category,
            priority=priority,
            search=search,
        )
        if not cases:
            raise ValidationError("No test cases match the selected filters to export.")

        project_name = data["run"]["project_name"]
        if fmt == "csv":
            csv_stream = export_to_csv(cases)
            return send_file(
                csv_stream,
                mimetype="text/csv; charset=utf-8",
                as_attachment=True,
                download_name=_safe_filename(project_name, "csv"),
            )

        xlsx_stream = export_to_excel(data["run"], cases)
        return send_file(
            xlsx_stream,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=_safe_filename(project_name, "xlsx"),
        )

    @app.post("/api/export")
    def api_export_inline():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise ValidationError("Request body must be valid JSON.")
        fmt = str(payload.get("format", "csv")).strip().lower()
        if fmt not in ("csv", "xlsx", "excel"):
            raise ValidationError("Export format must be 'csv' or 'xlsx'.")
        cases = payload.get("test_cases")
        if not isinstance(cases, list) or not cases:
            raise ValidationError("test_cases must be a non-empty list.")
        run_meta = payload.get("run") or {"project_name": "Exported Suite", "requirement": ""}
        if fmt == "csv":
            return send_file(
                export_to_csv(cases),
                mimetype="text/csv; charset=utf-8",
                as_attachment=True,
                download_name=_safe_filename(run_meta.get("project_name", "suite"), "csv"),
            )
        return send_file(
            export_to_excel(run_meta, cases),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=_safe_filename(run_meta.get("project_name", "suite"), "xlsx"),
        )

    # -------------------- Frontend Static Serving --------------------
    dist_dir = Path(Config.FRONTEND_DIST_DIR)
    frontend_dir = Path(Config.FRONTEND_DIR)

    @app.get("/")
    def serve_index():
        if (dist_dir / "index.html").is_file():
            return send_from_directory(dist_dir, "index.html")
        if (frontend_dir / "local_runtime.html").is_file():
            return send_from_directory(frontend_dir, "local_runtime.html")
        return jsonify({"message": "AI Test Case Generator API is running.", "docs": "/api/health"})

    @app.get("/styles/<path:filename>")
    def serve_styles(filename: str):
        return send_from_directory(frontend_dir / "src" / "styles", filename)

    @app.get("/<path:path>")
    def serve_spa_assets(path: str):
        if path.startswith("api/"):
            return jsonify({"error": {"code": "NOT_FOUND", "message": "API endpoint not found."}}), 404
        if (dist_dir / path).is_file():
            return send_from_directory(dist_dir, path)
        if (dist_dir / "index.html").is_file():
            return send_from_directory(dist_dir, "index.html")
        if (frontend_dir / "local_runtime.html").is_file():
            return send_from_directory(frontend_dir, "local_runtime.html")
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Resource not found."}}), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
