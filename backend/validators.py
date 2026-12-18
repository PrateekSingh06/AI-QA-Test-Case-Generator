import re
from typing import Any

VALID_CATEGORIES = ("Positive", "Negative", "Boundary")
VALID_PRIORITIES = ("High", "Medium", "Low")
VALID_STATUSES = ("Draft", "Reviewed", "Approved")
VALID_MODULES = (
    "auto",
    "auth",
    "form",
    "ecommerce",
    "payment",
    "api",
    "file_upload",
    "search",
    "crud",
    "workflow",
)
VALID_PROVIDERS = ("auto", "local", "openai", "ollama")


class AppError(Exception):
    """Base structured error for consistent JSON API responses."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.error_code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return {"error": payload}


class ValidationError(AppError):
    """Raised when request input fails validation."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="VALIDATION_ERROR",
            details=details,
        )


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND",
        )


def _derive_project_name(requirement: str) -> str:
    """Create a readable fallback project title from the requirement text."""
    first_line = requirement.strip().splitlines()[0]
    cleaned = re.sub(r"[^a-zA-Z0-9\s\-_]", " ", first_line)
    words = cleaned.split()
    if not words:
        return "Untitled Requirement"
    snippet = " ".join(words[:6])
    return snippet[:60] + ("..." if len(words) > 6 else "")


def validate_generate_payload(data: Any) -> dict[str, Any]:
    """Validate and normalize the /api/generate request payload."""
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")

    raw_requirement = data.get("requirement")
    if not isinstance(raw_requirement, str):
        raise ValidationError(
            "Requirement description is required and must be text.",
            {"field": "requirement"},
        )

    requirement = raw_requirement.strip()
    if len(requirement) < 10:
        raise ValidationError(
            "Please enter a project requirement of at least 10 characters.",
            {"field": "requirement", "minLength": 10},
        )
    if len(requirement) > 10000:
        raise ValidationError(
            "Requirement description cannot exceed 10,000 characters.",
            {"field": "requirement", "maxLength": 10000},
        )
    if not re.search(r"[a-zA-Z0-9]{2,}", requirement):
        raise ValidationError(
            "Requirement must contain meaningful words or numbers.",
            {"field": "requirement"},
        )

    raw_project_name = data.get("project_name", "")
    if raw_project_name is None:
        raw_project_name = ""
    if not isinstance(raw_project_name, str):
        raise ValidationError("Project name must be text.", {"field": "project_name"})
    project_name = raw_project_name.strip()
    if len(project_name) > 120:
        raise ValidationError(
            "Project name cannot exceed 120 characters.",
            {"field": "project_name", "maxLength": 120},
        )
    if not project_name:
        project_name = _derive_project_name(requirement)

    module_type = data.get("module_type", "auto")
    if not isinstance(module_type, str) or module_type not in VALID_MODULES:
        raise ValidationError(
            f"Invalid module_type. Allowed values: {', '.join(VALID_MODULES)}.",
            {"field": "module_type"},
        )

    include_types = data.get("include_types", list(VALID_CATEGORIES))
    if not isinstance(include_types, list) or not include_types:
        raise ValidationError(
            "At least one test case category (Positive, Negative, Boundary) must be selected.",
            {"field": "include_types"},
        )
    normalized_types: list[str] = []
    for item in include_types:
        if not isinstance(item, str) or item not in VALID_CATEGORIES:
            raise ValidationError(
                f"Invalid category '{item}'. Allowed: {', '.join(VALID_CATEGORIES)}.",
                {"field": "include_types"},
            )
        if item not in normalized_types:
            normalized_types.append(item)

    max_per_category = data.get("max_per_category", 5)
    if isinstance(max_per_category, bool) or not isinstance(max_per_category, int):
        raise ValidationError(
            "max_per_category must be an integer between 1 and 15.",
            {"field": "max_per_category"},
        )
    if max_per_category < 1 or max_per_category > 15:
        raise ValidationError(
            "max_per_category must be between 1 and 15.",
            {"field": "max_per_category"},
        )

    provider = data.get("provider", "auto")
    if not isinstance(provider, str) or provider not in VALID_PROVIDERS:
        raise ValidationError(
            f"Invalid provider. Allowed values: {', '.join(VALID_PROVIDERS)}.",
            {"field": "provider"},
        )

    return {
        "project_name": project_name,
        "requirement": requirement,
        "module_type": module_type,
        "include_types": normalized_types,
        "max_per_category": max_per_category,
        "provider": provider,
    }


def validate_test_case_update(data: Any) -> dict[str, Any]:
    """Validate partial updates to a saved test case."""
    if not isinstance(data, dict) or not data:
        raise ValidationError("Update payload must be a non-empty JSON object.")

    updates: dict[str, Any] = {}

    if "scenario" in data:
        scenario = data["scenario"]
        if not isinstance(scenario, str) or len(scenario.strip()) < 3:
            raise ValidationError("Test scenario must be at least 3 characters.", {"field": "scenario"})
        updates["scenario"] = scenario.strip()

    if "expected_result" in data:
        expected = data["expected_result"]
        if not isinstance(expected, str) or len(expected.strip()) < 3:
            raise ValidationError(
                "Expected result must be at least 3 characters.",
                {"field": "expected_result"},
            )
        updates["expected_result"] = expected.strip()

    if "steps" in data:
        steps = data["steps"]
        if isinstance(steps, str):
            parsed = [line.strip() for line in steps.splitlines() if line.strip()]
        elif isinstance(steps, list) and all(isinstance(s, str) for s in steps):
            parsed = [s.strip() for s in steps if s.strip()]
        else:
            raise ValidationError("Steps must be a list of strings or newline-separated text.", {"field": "steps"})
        if not parsed:
            raise ValidationError("At least one test step is required.", {"field": "steps"})
        updates["steps"] = parsed

    if "priority" in data:
        priority = data["priority"]
        if priority not in VALID_PRIORITIES:
            raise ValidationError(
                f"Invalid priority. Allowed: {', '.join(VALID_PRIORITIES)}.",
                {"field": "priority"},
            )
        updates["priority"] = priority

    if "category" in data:
        category = data["category"]
        if category not in VALID_CATEGORIES:
            raise ValidationError(
                f"Invalid category. Allowed: {', '.join(VALID_CATEGORIES)}.",
                {"field": "category"},
            )
        updates["category"] = category

    if "status" in data:
        status = data["status"]
        if status not in VALID_STATUSES:
            raise ValidationError(
                f"Invalid status. Allowed: {', '.join(VALID_STATUSES)}.",
                {"field": "status"},
            )
        updates["status"] = status

    if not updates:
        raise ValidationError("No valid fields provided for update.")

    return updates
