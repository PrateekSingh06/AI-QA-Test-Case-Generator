import json
import re
import urllib.error
import urllib.request
from typing import Any

from .config import Config

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "auth": (
        "login",
        "log in",
        "sign in",
        "signup",
        "sign up",
        "register",
        "registration",
        "password",
        "otp",
        "2fa",
        "mfa",
        "token",
        "jwt",
        "oauth",
        "sso",
        "session",
        "forgot password",
        "reset password",
        "lockout",
        "logout",
    ),
    "form": (
        "form",
        "input",
        "field",
        "email",
        "phone",
        "username",
        "name",
        "address",
        "zip",
        "postal",
        "date",
        "dob",
        "age",
        "submit",
        "validation",
        "profile",
        "dropdown",
    ),
    "payment": (
        "payment",
        "checkout",
        "pay",
        "card",
        "credit card",
        "debit",
        "stripe",
        "paypal",
        "billing",
        "invoice",
        "refund",
        "currency",
        "amount",
        "price",
        "discount",
        "coupon",
        "promo",
        "subscription",
    ),
    "ecommerce": (
        "cart",
        "wishlist",
        "order",
        "product",
        "catalog",
        "inventory",
        "stock",
        "quantity",
        "shipping",
        "delivery",
        "checkout",
        "sku",
    ),
    "file_upload": (
        "upload",
        "file",
        "attachment",
        "image",
        "photo",
        "avatar",
        "pdf",
        "csv",
        "excel",
        "xlsx",
        "document",
        "import",
        "media",
    ),
    "api": (
        "api",
        "endpoint",
        "rest",
        "graphql",
        "json",
        "payload",
        "webhook",
        "rate limit",
        "status code",
        "request",
        "response",
        "header",
        "bearer",
    ),
    "search": (
        "search",
        "filter",
        "sort",
        "pagination",
        "page",
        "query",
        "keyword",
        "export",
        "report",
        "table",
        "dashboard",
    ),
    "crud": (
        "create",
        "add",
        "edit",
        "update",
        "delete",
        "remove",
        "archive",
        "list",
        "view",
        "record",
        "manage",
        "task",
        "ticket",
        "note",
    ),
    "workflow": (
        "role",
        "admin",
        "permission",
        "rbac",
        "approve",
        "reject",
        "status",
        "notification",
        "alert",
        "email notification",
        "workflow",
        "audit",
    ),
}


def _detect_domains(requirement: str, module_type: str) -> list[str]:
    lowered = requirement.lower()
    scores: list[tuple[int, str]] = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > 0:
            scores.append((hits, domain))
    scores.sort(reverse=True)
    detected = [domain for _, domain in scores]

    if module_type != "auto" and module_type in DOMAIN_KEYWORDS:
        if module_type in detected:
            detected.remove(module_type)
        detected.insert(0, module_type)

    if not detected:
        detected = ["crud", "form"]
    return detected


def _extract_clauses(requirement: str) -> list[str]:
    """Split requirement into clean, actionable requirement phrases."""
    raw_chunks = re.split(r"[\r\n]+|(?<=[.!?])\s+|;\s*", requirement.strip())
    clauses: list[str] = []
    for chunk in raw_chunks:
        cleaned = re.sub(r"^[\-\*\u2022\d\.\)\s]+", "", chunk).strip()
        if len(cleaned) >= 12:
            clauses.append(cleaned.rstrip("."))
    return clauses[:8]


def _extract_numeric_constraints(requirement: str) -> list[dict[str, Any]]:
    """Extract numeric min/max/limit rules from requirement text for Boundary cases."""
    constraints: list[dict[str, Any]] = []
    lowered = requirement.lower()

    # Pattern 1: between X and Y <unit> / X to Y <unit> / X-Y <unit>
    range_pattern = re.compile(
        r"(?:between\s+)?(\d+)\s*(?:and|to|-)\s*(\d+)\s*(characters?|chars?|digits?|items?|users?|attempts?|mb|kb|gb|seconds?|mins?|minutes?|days?|years?|%|\$)?",
        re.IGNORECASE,
    )
    for match in range_pattern.finditer(requirement):
        low = int(match.group(1))
        high = int(match.group(2))
        unit = (match.group(3) or "units").strip()
        if 0 <= low < high <= 100000:
            constraints.append({"kind": "range", "min": low, "max": high, "unit": unit})

    # Pattern 2: min / at least N <unit>
    min_pattern = re.compile(
        r"(?:minimum|min|at\s+least|>=)\s*(?:of\s+)?(\d+)\s*(characters?|chars?|digits?|items?|years?|mb|kb|seconds?|minutes?|days?)?",
        re.IGNORECASE,
    )
    for match in min_pattern.finditer(lowered):
        val = int(match.group(1))
        unit = (match.group(2) or "units").strip()
        if 0 < val <= 100000:
            constraints.append({"kind": "min", "min": val, "unit": unit})

    # Pattern 3: max / up to / limit of N <unit>
    max_pattern = re.compile(
        r"(?:maximum|max|up\s+to|at\s+most|no\s+more\s+than|limit\s+(?:of\s+)?|<=)\s*(\d+)\s*(characters?|chars?|digits?|items?|files?|attempts?|mb|kb|gb|seconds?|minutes?|days?|rows?|results?)?",
        re.IGNORECASE,
    )
    for match in max_pattern.finditer(lowered):
        val = int(match.group(1))
        unit = (match.group(2) or "units").strip()
        if 0 < val <= 100000:
            constraints.append({"kind": "max", "max": val, "unit": unit})

    # Pattern 4: N failed attempts / N retries
    attempts_pattern = re.compile(r"(\d+)\s+(?:failed\s+)?(attempts?|tries|retries)", re.IGNORECASE)
    for match in attempts_pattern.finditer(lowered):
        val = int(match.group(1))
        unit = match.group(2).strip()
        if 1 <= val <= 100:
            constraints.append({"kind": "attempts", "max": val, "unit": unit})

    return constraints[:4]


def _short_phrase(text: str, max_len: int = 72) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rsplit(" ", 1)[0] + "..."


def _build_domain_templates(
    project_name: str,
    requirement: str,
    domains: list[str],
    clauses: list[str],
    constraints: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Assemble tailored Positive, Negative, and Boundary candidates."""
    lowered = requirement.lower()
    buckets: dict[str, list[dict[str, Any]]] = {
        "Positive": [],
        "Negative": [],
        "Boundary": [],
    }

    # 1. Clause-driven core requirement scenarios
    for idx, clause in enumerate(clauses[:3]):
        short = _short_phrase(clause, 68)
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": f"Verify valid execution for: {short}",
                "steps": [
                    f"Open the {project_name} interface with an authorized user session.",
                    f"Provide valid inputs satisfying the requirement: '{short}'.",
                    "Submit or trigger the primary action and observe system behavior.",
                ],
                "expected_result": f"Action completes successfully and persists expected state for '{short}'.",
                "priority": "High" if idx == 0 else "Medium",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": f"Reject invalid or incomplete input for: {short}",
                "steps": [
                    f"Navigate to the {project_name} feature covering '{short}'.",
                    "Submit malformed, missing, or unauthorized input data.",
                    "Inspect validation feedback, HTTP response, and persisted state.",
                ],
                "expected_result": "System rejects the request gracefully with a clear validation message and makes no partial state changes.",
                "priority": "High" if idx == 0 else "Medium",
            }
        )

    # 2. Numeric boundary constraints extracted directly from requirement text
    for constraint in constraints:
        kind = constraint["kind"]
        unit = constraint["unit"]
        if kind == "range":
            mn, mx = constraint["min"], constraint["max"]
            below = max(0, mn - 1)
            above = mx + 1
            buckets["Boundary"].append(
                {
                    "category": "Boundary",
                    "scenario": f"Verify minimum and maximum inclusive bounds ({mn} and {mx} {unit})",
                    "steps": [
                        f"Open {project_name} input workflow.",
                        f"Test with exact lower boundary value: {mn} {unit}.",
                        f"Repeat with exact upper boundary value: {mx} {unit}.",
                    ],
                    "expected_result": f"Both boundary values ({mn} {unit} and {mx} {unit}) are accepted without truncation or error.",
                    "priority": "High",
                }
            )
            buckets["Boundary"].append(
                {
                    "category": "Boundary",
                    "scenario": f"Reject out-of-range values outside {mn}-{mx} {unit} ({below} and {above})",
                    "steps": [
                        f"Open {project_name} input workflow.",
                        f"Enter value just below minimum ({below} {unit}) and submit.",
                        f"Enter value just above maximum ({above} {unit}) and submit.",
                    ],
                    "expected_result": f"System rejects {below} {unit} and {above} {unit} with explicit range validation errors.",
                    "priority": "High",
                }
            )
        elif kind == "min":
            mn = constraint["min"]
            below = max(0, mn - 1)
            buckets["Boundary"].append(
                {
                    "category": "Boundary",
                    "scenario": f"Verify lower boundary at {mn} {unit} vs below-minimum {below} {unit}",
                    "steps": [
                        f"Provide input with exactly {below} {unit} and attempt submission.",
                        f"Update input to exactly {mn} {unit} and re-submit.",
                    ],
                    "expected_result": f"{below} {unit} fails validation; {mn} {unit} is accepted cleanly.",
                    "priority": "High",
                }
            )
        elif kind in ("max", "attempts"):
            mx = constraint["max"]
            above = mx + 1
            if kind == "attempts":
                buckets["Boundary"].append(
                    {
                        "category": "Boundary",
                        "scenario": f"Verify threshold behavior at {mx} {unit} and lockout/limit on attempt #{above}",
                        "steps": [
                            f"Trigger {mx} consecutive invalid attempts on {project_name}.",
                            f"Perform attempt #{above} and observe system protection response.",
                        ],
                        "expected_result": f"Attempts 1-{mx} return standard validation errors; attempt #{above} triggers the configured rate limit/lockout.",
                        "priority": "High",
                    }
                )
            else:
                buckets["Boundary"].append(
                    {
                        "category": "Boundary",
                        "scenario": f"Verify upper limit boundary at {mx} {unit} vs overflow at {above} {unit}",
                        "steps": [
                            f"Submit payload/input at exact maximum limit ({mx} {unit}).",
                            f"Submit payload/input exceeding limit by 1 ({above} {unit}).",
                        ],
                        "expected_result": f"Exact limit ({mx} {unit}) succeeds; {above} {unit} is blocked with a clear limit exceeded error.",
                        "priority": "High",
                    }
                )

    # 3. Domain-specific Positive / Negative / Boundary coverage
    if "auth" in domains:
        buckets["Positive"].extend(
            [
                {
                    "category": "Positive",
                    "scenario": "Authenticate successfully with valid registered credentials",
                    "steps": [
                        "Open the authentication screen.",
                        "Enter a valid, active user identifier (email/username) and matching password.",
                        "Click Sign In and verify session establishment.",
                    ],
                    "expected_result": "User is authenticated, session/token is issued, and user lands on the authorized dashboard.",
                    "priority": "High",
                },
                {
                    "category": "Positive",
                    "scenario": "Verify password reset or session logout flow works cleanly",
                    "steps": [
                        "Trigger logout or password recovery using a verified account.",
                        "Follow the issued recovery/termination flow.",
                        "Attempt to access a protected route afterwards.",
                    ],
                    "expected_result": "Previous session token is invalidated and recovery/logout completes securely.",
                    "priority": "Medium",
                },
            ]
        )
        buckets["Negative"].extend(
            [
                {
                    "category": "Negative",
                    "scenario": "Deny access on invalid password or unregistered account",
                    "steps": [
                        "Enter a valid email with an incorrect password (and separately an unknown email).",
                        "Submit the login form.",
                    ],
                    "expected_result": "Authentication fails with HTTP 401 and a generic error message that avoids account enumeration.",
                    "priority": "High",
                },
                {
                    "category": "Negative",
                    "scenario": "Reject SQL injection or script payloads in credential fields",
                    "steps": [
                        "Enter `' OR 1=1 --` or `<script>alert(1)</script>` into login inputs.",
                        "Submit the authentication request.",
                    ],
                    "expected_result": "Input is safely sanitized/rejected; no unauthorized session or server error occurs.",
                    "priority": "High",
                },
            ]
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Test empty whitespace-only credentials and maximum credential length",
                "steps": [
                    "Submit blank or whitespace-only values in username/password fields.",
                    "Test password at maximum allowed length boundary and +1 character over limit.",
                ],
                "expected_result": "Empty/whitespace values trigger required-field errors; over-length passwords are rejected cleanly.",
                "priority": "Medium",
            }
        )

    if "form" in domains:
        if "email" in lowered:
            buckets["Negative"].append(
                {
                    "category": "Negative",
                    "scenario": "Reject malformed email addresses (missing '@', domain, or spaces)",
                    "steps": [
                        "Locate the email input field.",
                        "Enter invalid values such as 'user.domain.com', 'user@', and 'user name@test.com'.",
                        "Attempt to submit the form.",
                    ],
                    "expected_result": "Inline validation blocks submission and displays an invalid email format message.",
                    "priority": "High",
                }
            )
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Submit form with all mandatory and optional fields populated validly",
                "steps": [
                    "Fill all required fields with valid data and include valid optional fields.",
                    "Submit the form and reload the view.",
                ],
                "expected_result": "Form submits cleanly, confirmation appears, and submitted data persists accurately.",
                "priority": "High",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Block submission when mandatory fields are missing",
                "steps": [
                    "Leave one or more required fields empty.",
                    "Click Submit and inspect focus and error indicators.",
                ],
                "expected_result": "Submission is prevented and each missing required field displays an accessible validation prompt.",
                "priority": "High",
            }
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Verify leading/trailing whitespace trimming and special UTF-8 character handling",
                "steps": [
                    "Enter text with leading/trailing spaces and valid Unicode characters (e.g., accents, hyphens).",
                    "Submit and inspect stored value.",
                ],
                "expected_result": "Whitespace is trimmed consistently and valid UTF-8 characters are stored without corruption.",
                "priority": "Low",
            }
        )

    if "payment" in domains or "ecommerce" in domains:
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Complete checkout/payment successfully with valid payment details",
                "steps": [
                    "Select items/plan and proceed to checkout.",
                    "Apply valid payment method details and confirm total calculation.",
                    "Submit payment.",
                ],
                "expected_result": "Payment succeeds, receipt/order ID is generated, and inventory/order status updates accurately.",
                "priority": "High",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Handle declined card, expired card, or invalid coupon code gracefully",
                "steps": [
                    "Proceed to checkout with valid order items.",
                    "Submit an expired/declined test card or invalid promo code.",
                ],
                "expected_result": "Transaction is aborted without charging the user, cart remains intact, and a clear decline reason is shown.",
                "priority": "High",
            }
        )
        buckets["Boundary"].extend(
            [
                {
                    "category": "Boundary",
                    "scenario": "Reject zero or negative monetary amounts and zero item quantities",
                    "steps": [
                        "Attempt to enter quantity 0, -1, or payment amount 0.00 / -10.00.",
                        "Submit request to backend API and UI.",
                    ],
                    "expected_result": "System rejects zero/negative values on both client and server with a 400 validation error.",
                    "priority": "High",
                },
                {
                    "category": "Boundary",
                    "scenario": "Verify fractional currency precision (0.01 minimum unit and 2-decimal rounding)",
                    "steps": [
                        "Submit smallest valid payable unit (0.01) and values with >2 decimal places.",
                        "Verify stored ledger/invoice amount.",
                    ],
                    "expected_result": "Minimum positive amount succeeds or obeys floor rule; decimal precision is rounded consistently.",
                    "priority": "Medium",
                },
            ]
        )

    if "file_upload" in domains:
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Upload a supported file format within allowed file size",
                "steps": [
                    "Open the upload control.",
                    "Select a valid supported file (e.g., valid PDF/PNG/CSV) well under the size limit.",
                    "Confirm upload completion.",
                ],
                "expected_result": "File uploads with 100% progress, passes MIME/extension checks, and becomes accessible.",
                "priority": "High",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Reject unsupported file extensions or spoofed executable files",
                "steps": [
                    "Attempt to upload an unsupported file type (e.g., .exe, .sh) or renamed invalid binary.",
                    "Submit upload.",
                ],
                "expected_result": "Server rejects the file based on MIME/header inspection and displays an unsupported file format error.",
                "priority": "High",
            }
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Verify 0-byte empty file rejection and exact maximum file size limit",
                "steps": [
                    "Upload an empty 0-byte file.",
                    "Upload a file at exact maximum allowed size and another 1 KB above the maximum.",
                ],
                "expected_result": "0-byte and oversized files are rejected; exact-limit file uploads successfully.",
                "priority": "Medium",
            }
        )

    if "api" in domains:
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Return HTTP 200/201 with valid JSON schema for well-formed API request",
                "steps": [
                    "Send an authenticated API request with valid headers and JSON body.",
                    "Validate response status code, Content-Type, and response schema.",
                ],
                "expected_result": "Endpoint returns 2xx status with expected JSON structure and persisted data.",
                "priority": "High",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Return structured 400/401/415 errors for malformed JSON or missing auth header",
                "steps": [
                    "Send request with broken JSON syntax or missing Authorization token.",
                    "Inspect HTTP status and error payload.",
                ],
                "expected_result": "API responds with clean JSON error payload (400/401) and never leaks stack traces.",
                "priority": "High",
            }
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Verify API pagination/payload limits at boundary sizes (0, 1, max limit)",
                "steps": [
                    "Call API with page=1, limit=1 and limit=max_allowed.",
                    "Repeat with limit=0, limit=-1, and limit=max_allowed+1.",
                ],
                "expected_result": "Valid boundaries return accurate slices; invalid/oversized limits return 400 validation errors.",
                "priority": "Medium",
            }
        )

    if "search" in domains:
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Filter and sort records accurately using matching keywords and criteria",
                "steps": [
                    "Enter a known search keyword and select category/priority filters.",
                    "Verify displayed results and result count.",
                ],
                "expected_result": "Dashboard displays only matching records in the selected sort order with accurate counts.",
                "priority": "Medium",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Display graceful empty state for non-matching search or special characters",
                "steps": [
                    "Search for a non-existent string or regex meta-characters like '[]()*?%'.",
                    "Observe UI and API response.",
                ],
                "expected_result": "No crash or query error occurs; a clear 'No matching records found' empty state is displayed.",
                "priority": "Medium",
            }
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Verify single-character search and maximum query length handling",
                "steps": [
                    "Search with a 1-character term, then with a 256+ character string.",
                    "Verify response latency and UI layout.",
                ],
                "expected_result": "Search executes safely without UI overflow or server timeout.",
                "priority": "Low",
            }
        )

    if "crud" in domains or "workflow" in domains:
        buckets["Positive"].append(
            {
                "category": "Positive",
                "scenario": "Verify end-to-end Create, Read, Update, and Delete persistence in SQLite/storage",
                "steps": [
                    "Create a new record and verify it appears in the dashboard.",
                    "Edit an attribute, refresh the page, then delete the record.",
                ],
                "expected_result": "Each CRUD operation persists across page reloads and deletion removes the record cleanly.",
                "priority": "High",
            }
        )
        buckets["Negative"].append(
            {
                "category": "Negative",
                "scenario": "Return 404/403 when accessing or modifying a non-existent or unauthorized resource",
                "steps": [
                    "Send update/delete request targeting a non-existent ID (e.g., 999999) or unauthorized role.",
                    "Verify error message and existing records.",
                ],
                "expected_result": "System returns 404/403 with descriptive error feedback and leaves existing data untouched.",
                "priority": "Medium",
            }
        )
        buckets["Boundary"].append(
            {
                "category": "Boundary",
                "scenario": "Verify behavior on empty dataset (0 records) and rapid consecutive submissions",
                "steps": [
                    "Open the dashboard when 0 records exist.",
                    "Double-click or trigger two rapid submissions back-to-back.",
                ],
                "expected_result": "Empty state renders cleanly; duplicate rapid clicks are debounced or handled idempotently.",
                "priority": "Medium",
            }
        )

    # Universal fallback boundary cases if constraints/domains produced fewer Boundary tests
    buckets["Boundary"].extend(
        [
            {
                "category": "Boundary",
                "scenario": "Verify minimum valid text length vs maximum field character limit",
                "steps": [
                    "Submit minimum valid non-empty input length (e.g., 1 valid character or minimum threshold).",
                    "Submit input at exact maximum allowed length and +1 character beyond max.",
                ],
                "expected_result": "Exact min and max inputs are accepted; over-limit input triggers a clear length validation error.",
                "priority": "Medium",
            },
            {
                "category": "Boundary",
                "scenario": "Verify concurrent or duplicate request handling at system boundaries",
                "steps": [
                    "Trigger two simultaneous actions with identical payloads.",
                    "Inspect database records and UI state.",
                ],
                "expected_result": "System maintains data integrity without race conditions or corrupted records.",
                "priority": "Low",
            },
        ]
    )

    return buckets


def _generate_with_local_nlp(
    project_name: str,
    requirement: str,
    module_type: str,
    include_types: list[str],
    max_per_category: int,
) -> list[dict[str, Any]]:
    domains = _detect_domains(requirement, module_type)
    clauses = _extract_clauses(requirement)
    constraints = _extract_numeric_constraints(requirement)
    buckets = _build_domain_templates(project_name, requirement, domains, clauses, constraints)

    selected: list[dict[str, Any]] = []
    seen_scenarios: set[str] = set()

    for category in include_types:
        count = 0
        for item in buckets.get(category, []):
            key = item["scenario"].strip().lower()
            if key in seen_scenarios:
                continue
            seen_scenarios.add(key)
            selected.append(item)
            count += 1
            if count >= max_per_category:
                break

    # Guarantee sequential Test Case IDs (TC-001, TC-002, ...)
    final_cases: list[dict[str, Any]] = []
    for index, case in enumerate(selected, start=1):
        final_cases.append(
            {
                "test_case_id": f"TC-{index:03d}",
                "category": case["category"],
                "scenario": case["scenario"],
                "steps": case["steps"],
                "expected_result": case["expected_result"],
                "priority": case["priority"],
                "status": "Draft",
            }
        )
    return final_cases


def _normalize_llm_cases(raw_cases: Any, include_types: list[str]) -> list[dict[str, Any]]:
    """Validate and normalize AI-returned JSON test cases into strict schema."""
    if not isinstance(raw_cases, list):
        raise ValueError("LLM output must contain a JSON array of test cases.")

    normalized: list[dict[str, Any]] = []
    for item in raw_cases:
        if not isinstance(item, dict):
            continue
        category = str(item.get("category", "")).strip().title()
        if category not in ("Positive", "Negative", "Boundary") or category not in include_types:
            continue
        scenario = str(item.get("scenario", "")).strip()
        expected = str(item.get("expected_result", "")).strip()
        raw_steps = item.get("steps", [])
        if isinstance(raw_steps, str):
            steps = [s.strip() for s in raw_steps.splitlines() if s.strip()]
        elif isinstance(raw_steps, list):
            steps = [str(s).strip() for s in raw_steps if str(s).strip()]
        else:
            steps = []
        priority = str(item.get("priority", "Medium")).strip().title()
        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"

        if scenario and expected and steps:
            normalized.append(
                {
                    "test_case_id": f"TC-{len(normalized) + 1:03d}",
                    "category": category,
                    "scenario": scenario,
                    "steps": steps,
                    "expected_result": expected,
                    "priority": priority,
                    "status": "Draft",
                }
            )
    if not normalized:
        raise ValueError("No valid test cases found in LLM response.")
    return normalized


def _call_openai(
    project_name: str,
    requirement: str,
    include_types: list[str],
    max_per_category: int,
) -> list[dict[str, Any]]:
    prompt = (
        f"Generate QA test cases for project '{project_name}'.\n"
        f"Requirement:\n{requirement}\n\n"
        f"Include categories: {', '.join(include_types)}. Up to {max_per_category} per category.\n"
        "Return ONLY valid JSON: {\"test_cases\": [{\"category\": \"Positive|Negative|Boundary\", "
        "\"scenario\": \"...\", \"steps\": [\"...\", \"...\"], \"expected_result\": \"...\", "
        "\"priority\": \"High|Medium|Low\"}]}"
    )
    body = json.dumps(
        {
            "model": Config.OPENAI_MODEL,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You are a senior QA architect outputting strict JSON."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.3,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    return _normalize_llm_cases(parsed.get("test_cases"), include_types)


def _call_ollama(
    project_name: str,
    requirement: str,
    include_types: list[str],
    max_per_category: int,
) -> list[dict[str, Any]]:
    prompt = (
        f"Generate QA test cases for project '{project_name}'.\n"
        f"Requirement:\n{requirement}\n\n"
        f"Include categories: {', '.join(include_types)}. Up to {max_per_category} per category.\n"
        "Return ONLY JSON with key 'test_cases' containing objects with keys: "
        "category (Positive|Negative|Boundary), scenario, steps (array), expected_result, priority (High|Medium|Low)."
    )
    body = json.dumps(
        {
            "model": Config.OLLAMA_MODEL,
            "prompt": prompt,
            "format": "json",
            "stream": False,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{Config.OLLAMA_URL.rstrip('/')}/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parsed = json.loads(data.get("response", "{}"))
    return _normalize_llm_cases(parsed.get("test_cases"), include_types)


def generate_test_cases(
    project_name: str,
    requirement: str,
    module_type: str = "auto",
    include_types: list[str] | None = None,
    max_per_category: int = 5,
    provider: str = "auto",
) -> tuple[list[dict[str, Any]], str]:
    """Generate structured test cases using configured LLM or local NLP engine."""
    types = include_types or ["Positive", "Negative", "Boundary"]

    if provider in ("openai", "auto") and Config.OPENAI_API_KEY:
        try:
            cases = _call_openai(project_name, requirement, types, max_per_category)
            return cases, f"openai:{Config.OPENAI_MODEL}"
        except Exception:
            if provider == "openai":
                # Graceful fallback to local engine while noting fallback
                pass

    if provider == "ollama":
        try:
            cases = _call_ollama(project_name, requirement, types, max_per_category)
            return cases, f"ollama:{Config.OLLAMA_MODEL}"
        except Exception:
            pass

    cases = _generate_with_local_nlp(
        project_name=project_name,
        requirement=requirement,
        module_type=module_type,
        include_types=types,
        max_per_category=max_per_category,
    )
    return cases, "local-nlp"
