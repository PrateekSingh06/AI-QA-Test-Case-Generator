import csv
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

EXPORT_HEADERS = [
    "Test Case ID",
    "Category",
    "Test Scenario",
    "Test Steps",
    "Expected Result",
    "Priority",
    "Status",
]


def filter_test_cases(
    test_cases: list[dict[str, Any]],
    category: str | None = None,
    priority: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """Filter test cases by category, priority, and search query."""
    filtered = test_cases
    if category and category != "All":
        filtered = [tc for tc in filtered if tc.get("category") == category]
    if priority and priority != "All":
        filtered = [tc for tc in filtered if tc.get("priority") == priority]
    if search:
        needle = search.strip().lower()
        if needle:
            filtered = [
                tc
                for tc in filtered
                if needle in tc.get("test_case_id", "").lower()
                or needle in tc.get("scenario", "").lower()
                or needle in tc.get("expected_result", "").lower()
                or needle in tc.get("steps_text", "").lower()
            ]
    return filtered


def export_to_csv(test_cases: list[dict[str, Any]]) -> io.BytesIO:
    """Serialize test cases into UTF-8 BOM CSV bytes for clean Excel compatibility."""
    text_buffer = io.StringIO()
    writer = csv.writer(text_buffer, quoting=csv.QUOTE_MINIMAL)
    writer.writerow(EXPORT_HEADERS)

    for tc in test_cases:
        steps_value = tc.get("steps_text") or "\n".join(
            f"{idx + 1}. {step}" for idx, step in enumerate(tc.get("steps", []))
        )
        writer.writerow(
            [
                tc.get("test_case_id", ""),
                tc.get("category", ""),
                tc.get("scenario", ""),
                steps_value,
                tc.get("expected_result", ""),
                tc.get("priority", ""),
                tc.get("status", "Draft"),
            ]
        )

    byte_buffer = io.BytesIO(text_buffer.getvalue().encode("utf-8-sig"))
    byte_buffer.seek(0)
    return byte_buffer


def export_to_excel(run: dict[str, Any], test_cases: list[dict[str, Any]]) -> io.BytesIO:
    """Create a formatted multi-sheet Excel (.xlsx) workbook for the test suite."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Test Cases"

    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    title_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_fill = PatternFill(start_color="312E81", end_color="312E81", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    category_fills = {
        "Positive": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
        "Negative": PatternFill(start_color="FFE4E6", end_color="FFE4E6", fill_type="solid"),
        "Boundary": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
    }
    category_fonts = {
        "Positive": Font(bold=True, color="166534"),
        "Negative": Font(bold=True, color="9F1239"),
        "Boundary": Font(bold=True, color="92400E"),
    }
    priority_fills = {
        "High": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "Medium": PatternFill(start_color="E0E7FF", end_color="E0E7FF", fill_type="solid"),
        "Low": PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid"),
    }
    priority_fonts = {
        "High": Font(bold=True, color="991B1B"),
        "Medium": Font(bold=True, color="3730A3"),
        "Low": Font(bold=True, color="334155"),
    }

    # Banner row
    ws.merge_cells("A1:G1")
    ws["A1"] = f"AI Test Case Suite — {run.get('project_name', 'Generated Suite')}"
    ws["A1"].font = Font(size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    # Meta row
    ws.merge_cells("A2:G2")
    ws["A2"] = (
        f"Generated: {run.get('created_at', '')}   |   "
        f"Engine: {run.get('engine_used', 'local-nlp')}   |   "
        f"Total Cases: {len(test_cases)}"
    )
    ws["A2"].font = Font(size=10, italic=True, color="475569")
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Header row (row 4)
    header_row = 4
    ws.row_dimensions[header_row].height = 24
    for col_idx, header in enumerate(EXPORT_HEADERS, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = cell_border

    # Data rows
    for idx, tc in enumerate(test_cases):
        row_num = header_row + 1 + idx
        steps_value = tc.get("steps_text") or "\n".join(
            f"{i + 1}. {step}" for i, step in enumerate(tc.get("steps", []))
        )
        row_values = [
            tc.get("test_case_id", ""),
            tc.get("category", ""),
            tc.get("scenario", ""),
            steps_value,
            tc.get("expected_result", ""),
            tc.get("priority", ""),
            tc.get("status", "Draft"),
        ]
        line_count = max(
            2,
            steps_value.count("\n") + 1,
            len(str(tc.get("scenario", ""))) // 42 + 1,
            len(str(tc.get("expected_result", ""))) // 42 + 1,
        )
        ws.row_dimensions[row_num].height = min(140, max(24, line_count * 15))

        for col_idx, value in enumerate(row_values, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=value)
            cell.border = cell_border
            if col_idx in (1, 2, 6, 7):
                cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
            else:
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

            if idx % 2 == 1:
                cell.fill = zebra_fill

            if col_idx == 1:
                cell.font = Font(bold=True, color="1E293B")
            elif col_idx == 2 and value in category_fills:
                cell.fill = category_fills[value]
                cell.font = category_fonts[value]
            elif col_idx == 6 and value in priority_fills:
                cell.fill = priority_fills[value]
                cell.font = priority_fonts[value]

    column_widths = [15, 13, 38, 48, 42, 12, 13]
    for col_idx, width in enumerate(column_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.freeze_panes = f"A{header_row + 1}"
    ws.auto_filter.ref = f"A{header_row}:G{max(header_row, header_row + len(test_cases))}"

    # Summary & Requirement sheet
    summary_ws = wb.create_sheet(title="Summary")
    summary_ws["A1"] = "Project Name"
    summary_ws["B1"] = run.get("project_name", "")
    summary_ws["A2"] = "Module Type"
    summary_ws["B2"] = run.get("module_type", "auto")
    summary_ws["A3"] = "Created At"
    summary_ws["B3"] = run.get("created_at", "")
    summary_ws["A4"] = "Requirement Description"
    summary_ws["B4"] = run.get("requirement", "")
    summary_ws["B4"].alignment = Alignment(wrap_text=True, vertical="top")

    for r in range(1, 5):
        summary_ws[f"A{r}"].font = Font(bold=True, color="1E293B")

    counts = {
        "Positive": sum(1 for tc in test_cases if tc.get("category") == "Positive"),
        "Negative": sum(1 for tc in test_cases if tc.get("category") == "Negative"),
        "Boundary": sum(1 for tc in test_cases if tc.get("category") == "Boundary"),
        "High Priority": sum(1 for tc in test_cases if tc.get("priority") == "High"),
        "Medium Priority": sum(1 for tc in test_cases if tc.get("priority") == "Medium"),
        "Low Priority": sum(1 for tc in test_cases if tc.get("priority") == "Low"),
    }
    summary_ws["A6"] = "Metric"
    summary_ws["B6"] = "Count"
    summary_ws["A6"].font = Font(bold=True, color="FFFFFF")
    summary_ws["B6"].font = Font(bold=True, color="FFFFFF")
    summary_ws["A6"].fill = header_fill
    summary_ws["B6"].fill = header_fill

    for offset, (label, count) in enumerate(counts.items(), start=7):
        summary_ws[f"A{offset}"] = label
        summary_ws[f"B{offset}"] = count

    summary_ws.column_dimensions["A"].width = 24
    summary_ws.column_dimensions["B"].width = 80
    summary_ws.row_dimensions[4].height = 90

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output
