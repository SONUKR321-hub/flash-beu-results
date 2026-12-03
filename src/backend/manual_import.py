"""Import result summaries that users have obtained from BEU's official portal.

This module deliberately does not automate CAPTCHA solving or scrape the portal.
"""

from io import BytesIO
import re

import pandas as pd


_TEMPLATE = (
    "Registration No,Student Name,College Code,College Name,Branch,Semester,Exam Held,SGPA,CGPA,Status\n"
)

_ALIASES = {
    "registration no": "Registration No",
    "registration number": "Registration No",
    "reg no": "Registration No",
    "redg no": "Registration No",
    "student name": "Student Name",
    "name": "Student Name",
    "college code": "College Code",
    "college name": "College Name",
    "branch": "Branch",
    "branch name": "Branch",
    "course": "Branch",
    "semester": "Semester",
    "exam held": "Exam Held",
    "exam session": "Exam Held",
    "sgpa": "SGPA",
    "cgpa": "CGPA",
    "status": "Status",
    "result": "Status",
    "total marks": "Total Marks",
}


def template_csv_bytes() -> bytes:
    """Return a blank UTF-8 CSV template for manually verified result summaries."""
    return _TEMPLATE.encode("utf-8-sig")


def _normalize_header(value: object) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", str(value).strip().lower()).strip()


def load_manual_results_csv(file_bytes: bytes) -> pd.DataFrame:
    """Validate and normalize a user-provided CSV into the app's result schema."""
    try:
        source = pd.read_csv(BytesIO(file_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError("The file could not be read as a CSV.") from exc

    if source.empty:
        raise ValueError("The CSV has no result rows.")

    renamed = {}
    for column in source.columns:
        normalized = _normalize_header(column)
        canonical = _ALIASES.get(normalized)
        if canonical:
            renamed[column] = canonical
        elif str(column).strip().startswith("Sub_"):
            renamed[column] = str(column).strip()

    data = source.rename(columns=renamed)
    required = {"Registration No", "SGPA", "Status"}
    missing = sorted(required - set(data.columns))
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    data["Registration No"] = data["Registration No"].astype(str).str.strip()
    invalid = ~data["Registration No"].str.fullmatch(r"\d{11}")
    if invalid.any():
        rows = ", ".join(str(index + 2) for index in data.index[invalid][:5])
        raise ValueError(f"Registration numbers must contain 11 digits (CSV row(s): {rows}).")

    if data["Registration No"].duplicated().any():
        raise ValueError("The CSV contains duplicate registration numbers.")

    data["SGPA"] = pd.to_numeric(data["SGPA"], errors="coerce")
    if data["SGPA"].isna().any() or (~data["SGPA"].between(0, 10)).any():
        raise ValueError("SGPA must be a number from 0 to 10 for every row.")

    status = data["Status"].astype(str).str.strip().str.upper()
    mapped = status.map({
        "PASS": "PASS",
        "PASSED": "PASS",
        "PROMOTED": "PASS",
        "FAIL": "FAIL",
        "FAILED": "FAIL",
        "BACK": "FAIL",
        "BACKLOG": "FAIL",
    })
    mapped = mapped.mask(status.str.startswith("PASS"), "PASS")
    mapped = mapped.mask(status.str.startswith(("FAIL", "BACK")), "FAIL")
    if mapped.isna().any():
        raise ValueError("Status must be PASS or FAIL for every row.")
    data["Status"] = mapped

    if "Student Name" not in data.columns:
        data["Student Name"] = ""
    data["Student Name"] = data["Student Name"].astype(str).str.strip()
    blank_name = data["Student Name"].eq("")
    data.loc[blank_name, "Student Name"] = (
        "Student " + data.loc[blank_name, "Registration No"].str[-3:]
    )

    if "College Code" not in data.columns:
        data["College Code"] = data["Registration No"].str[5:8]
    else:
        data["College Code"] = data["College Code"].astype(str).str.strip()
        blank_college = data["College Code"].eq("")
        data.loc[blank_college, "College Code"] = (
            data.loc[blank_college, "Registration No"].str[5:8]
        )
    if "College Name" not in data.columns:
        data["College Name"] = ""
    if "Branch" not in data.columns:
        data["Branch"] = data["Registration No"].str[2:5]
    else:
        data["Branch"] = data["Branch"].astype(str).str.strip()
        blank_branch = data["Branch"].eq("")
        data.loc[blank_branch, "Branch"] = data.loc[blank_branch, "Registration No"].str[2:5]
    if "Semester" not in data.columns:
        data["Semester"] = ""
    if "Exam Held" not in data.columns:
        data["Exam Held"] = ""
    if "CGPA" in data.columns:
        data["CGPA"] = pd.to_numeric(data["CGPA"], errors="coerce")
        data["CGPA"] = data["CGPA"].where(data["CGPA"].between(0, 10), data["SGPA"])
    else:
        data["CGPA"] = data["SGPA"]

    data["Course"] = data["Branch"]
    data["Theory Failure Count"] = 0
    if "Total Marks" not in data.columns:
        data["Total Marks"] = 0
    data["Total Marks"] = pd.to_numeric(data["Total Marks"], errors="coerce").fillna(0)
    data["Source"] = "Imported CSV"

    base_columns = [
        "Registration No", "Student Name", "College Code", "College Name",
        "Branch", "Course", "Semester", "Exam Held", "SGPA", "CGPA",
        "Status", "Theory Failure Count", "Total Marks", "Source",
    ]
    subject_columns = [column for column in data.columns if column.startswith("Sub_")]
    return data[base_columns + subject_columns].copy()
