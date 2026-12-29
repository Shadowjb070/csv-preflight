"""Local, read-only CSV preflight checks. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Issue:
    code: str
    line: int | None
    detail: str


class SchemaError(ValueError):
    pass


def load_schema(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        schema = json.load(f)
    if not isinstance(schema, dict):
        raise SchemaError("Schema must be an object.")
    allowed = {"required", "nonblank", "unique", "allow_extra"}
    if set(schema) - allowed:
        raise SchemaError("Unknown schema keys.")
    for name in ("required", "nonblank", "unique"):
        values = schema.get(name, [])
        if (not isinstance(values, list) or
            not all(isinstance(v, str) and v and v == v.strip() for v in values) or
            len(set(values)) != len(values)):
            raise SchemaError(f"{name} must be a list of distinct nonempty column names.")
    if not set(schema.get("nonblank", [])) <= set(schema.get("required", [])):
        raise SchemaError("nonblank columns must also be required.")
    if not set(schema.get("unique", [])) <= set(schema.get("required", [])):
        raise SchemaError("unique columns must also be required.")
    if not isinstance(schema.get("allow_extra", True), bool):
        raise SchemaError("allow_extra must be true or false.")
    return schema


def inspect_csv(path: Path, schema: dict, delimiter: str = ",", limit: int = 100) -> dict:
    """Return diagnostics without including data-cell values or modifying input."""
    issues: list[Issue] = []
    total_issues = 0
    rows = 0
    def add(code: str, line: int | None, detail: str) -> None:
        nonlocal total_issues
        total_issues += 1
        if len(issues) < limit:
            issues.append(Issue(code, line, detail))

    required = set(schema.get("required", []))
    nonblank = set(schema.get("nonblank", []))
    unique = set(schema.get("unique", []))
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter, strict=True)
        try:
            header = next(reader, None)
            if not header:
                add("missing_header", 1, "A nonempty header row is required.")
            else:
                header = [value.strip() for value in header]
                if "" in header:
                    add("blank_header", 1, "One or more column names are blank.")
                if len(set(header)) != len(header):
                    add("duplicate_header", 1, "Column names must be unique after trimming.")
                # Column positions, rather than potentially sensitive headers, go in diagnostics.
                for index, name in enumerate(schema.get("required", []), start=1):
                    if name not in header:
                        add("missing_column", 1, f"Required schema column #{index} is missing.")
                if not schema.get("allow_extra", True):
                    for pos, name in enumerate(header, start=1):
                        if name not in required:
                            add("extra_column", 1, f"Unexpected column at position {pos}.")
                indices = {name: i for i, name in enumerate(header)}
                seen = {name: set() for name in unique if name in indices}
                while True:
                    start = reader.line_num + 1
                    row = next(reader, None)
                    if row is None:
                        break
                    if not row:  # Skip physically empty records, not all-empty rows.
                        continue
                    rows += 1
                    if len(row) != len(header):
                        add("row_width", start, f"Expected {len(header)} cells; found {len(row)}.")
                        continue
                    for name in sorted(nonblank & indices.keys()):
                        i = indices[name]
                        if not row[i].strip():
                            add("blank_required", start, f"Empty value in column {i + 1}.")
                    for name in sorted(seen):
                        i = indices[name]
                        value = row[i].strip()
                        if not value:  # Blankness is controlled separately by nonblank.
                            continue
                        if value in seen[name]:
                            add("duplicate_value", start, f"Repeated value in column {i + 1}.")
                        else:
                            seen[name].add(value)
        except csv.Error:
            add("parse_error", reader.line_num or 1, "CSV syntax error.")
    return {"ok": total_issues == 0, "rows_checked": rows,
            "issue_count": total_issues, "issues": [asdict(i) for i in issues],
            "truncated": total_issues > len(issues)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="UTF-8 CSV file")
    parser.add_argument("--schema", type=Path, required=True, help="JSON rules")
    parser.add_argument("--delimiter", choices=[",", ";", "tab", "|"], default=",")
    parser.add_argument("--max-issues", type=int, default=100)
    parser.add_argument("--json", action="store_true", help="Machine-readable report")
    args = parser.parse_args(argv)
    if args.max_issues < 1:
        parser.error("--max-issues must be positive.")
    try:
        result = inspect_csv(args.csv, load_schema(args.schema),
                             "\t" if args.delimiter == "tab" else args.delimiter,
                             args.max_issues)
    except (OSError, UnicodeError, json.JSONDecodeError, SchemaError) as exc:
        # OS errors and JSON errors can contain sensitive paths/text; do not print them.
        message = str(exc) if isinstance(exc, SchemaError) else "Could not read the input or schema."
        if args.json:
            print(json.dumps({"ok": False, "error": message}))
        else:
            print(message, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{'PASS' if result['ok'] else 'FAIL'}: {result['rows_checked']} records, "
              f"{result['issue_count']} issues")
        for issue in result["issues"]:
            print(f"Line {issue['line']}: {issue['code']} — {issue['detail']}")
        if result["truncated"]:
            print("Additional issues omitted; increase --max-issues to see more.")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
