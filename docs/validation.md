# Validation

Checked locally on 20 November 2026:

- `python -m pytest -q`: 9 passed. Covers API persistence in a disposable SQLite
  database, package state sharing, session pause/resume, planner allocation and
  exam cutoff, mocked intent classification, network failure, CLI help and paths.
- `npm run lint` in `dashboard`: passed TypeScript checking.
- Python package metadata and wheel build: passed using local build dependencies.
- `npm run build` in `dashboard`: passed; Vite reported an existing bundle-size
  warning for the main JavaScript chunk (about 899 kB before gzip).
- All 46 maintained Python modules parse, and package-qualified import targets exist.
- The new runtime data folders contain only placeholders. No `.env`, source database,
  original Git metadata or common credential-pattern strings were copied.

The retained FastAPI startup hook emits a deprecation warning. Hardware operation,
model downloads, full ML dependency installation and real cloud requests were not
exercised. Historical experiments are excluded from automated test collection.
