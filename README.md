# CSV Preflight

A small, local command-line tool for checking CSV files against a schema **before** importing them. Use it with inventory exports, migrations, spreadsheets, or CI pipelines where unexpected columns, blank cells and duplicate identifiers can cause wrong records or failed imports.

CSV Preflight reads files locally, uses the Python standard library, and never modifies the input. Diagnostics intentionally omit data-cell values and actual header names.

## Browser application

**[Try CSV Preflight in your browser](https://shadowjb070.github.io/csv-preflight/)** — no sign-in or installation required.

Open [docs/index.html](docs/index.html) after downloading the repository. The standalone file includes the full validator, editable schema, drag-and-drop input, examples and a JSON report export. It runs locally on modern desktop and mobile browsers without network requests for validation. UTF-8 inputs up to 10 MB and 1–1000 report details are supported.

## Quick start

Requires Python 3.10 or newer. Clone or download the repository, then run from its root:

```sh
python csv_preflight.py examples/valid.csv --schema examples/schema.json
python csv_preflight.py examples/invalid.csv --schema examples/schema.json --json
```

On Windows, use `py` instead of `python` if appropriate. The first example passes. The second deliberately contains a duplicated identifier, a blank name and a row with too many cells.

## Define a schema

```json
{
  "required": ["id", "name", "quantity"],
  "nonblank": ["id", "name"],
  "unique": ["id"],
  "allow_extra": false
}
```

- Required columns may appear in any order. Header whitespace is trimmed; names are case-sensitive.
- `nonblank` rejects missing or whitespace-only data. `unique` rejects repeated nonblank values after trimming. Both must be subsets of `required`.
- Set `allow_extra` to true (default) if unlisted columns are permitted.
- Blank/duplicate headers, wrong-width records and invalid CSV syntax are reported.
- Default delimiter is comma; use `--delimiter tab`, `--delimiter ';'` or `--delimiter '|'` as needed.
- UTF-8 files, optionally with a BOM, are supported. Quoted commas and quoted multiline values work.
- Use `--max-issues 20` to cap diagnostics while still counting all issues.

Exit codes: **0** valid; **1** validation failed; **2** input/schema could not be read or command usage was invalid. `--json` emits an object with counts and diagnostic codes, useful in scripts. Line numbers refer to the first physical line of a CSV record (or the parser error line).

## What it does not do

This is an import preflight, not a complete data-quality system. It does not validate data types, perform fuzzy column matching, repair files, replace source-system validation, or sanitize values for spreadsheet execution. It reads the file sequentially but stores distinct values for configured unique columns in memory; do not use it on enormous files without estimating memory needs. Diagnostic output reveals line and column positions and record counts, so handle it according to your data policy.

## Tests

```sh
python -m unittest discover -s tests -v
node tests/test_browser.cjs
```

## Contributions

Issues and pull requests are welcome. Use invented CSV fixtures, never real customer or financial data. Include a failing test when reporting parser behavior, and document any CLI or schema change. This is an early-stage open-source project; there are no adoption or production-readiness claims.

## License

MIT; see [LICENSE](LICENSE).

## Roadmap

The initial release focuses on schema and identifier checks. Future changes
will be driven by reproducible bug reports and actual use: type constraints,
explicit header alias mapping, and memory-bounded uniqueness checking are
possible additions. No timeline or adoption claim is implied.
