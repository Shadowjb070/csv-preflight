# Contributing

Run the automated tests before proposing a change:

    python -m unittest discover -s tests -v

Use synthetic examples only, especially in issues and attachments. A good bug
report includes the Python version, the relevant schema, a minimal invented
CSV, the command run, and expected versus observed behavior. Remove private
file paths and values. Preserve the command's exit-code contract and
read-only behavior; include tests for changes to the schema or parser.
