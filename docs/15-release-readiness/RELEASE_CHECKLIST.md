# Release Checklist

## Baseline

| Check | Status | Evidence |
| --- | --- | --- |
| Current branch is `main` | PASS | `git rev-parse --abbrev-ref HEAD` returned `main`. |
| Working tree clean before audit docs | PASS | `git status --short --branch` showed no tracked changes before docs were created. |
| Local HEAD equals required baseline | PASS | `5e136d9b2f98b443553fc9927e29166ffea86fea`. |
| Local `main` equals `origin/main` | PASS | `origin/main` resolved to same SHA. |
| `docscope-mvp-v1` tag exists | PASS | Tag points at HEAD. |
| Tag dereferences to baseline | PASS | `git rev-parse 'docscope-mvp-v1^{}'` matched baseline. |
| P01-P13 complete | PASS | Master plan and phase docs show P01-P13 `COMPLETE`. |
| No P14 exists | PASS | No P14 phase file found. |
| No generated/runtime dirs tracked | PASS | Tracked-file scan found no `node_modules`, `.next`, `__pycache__`, or `.pytest_cache`. |

## Backend

| Check | Status | Evidence |
| --- | --- | --- |
| Ruff lint | PASS | `.\.venv\Scripts\python -m ruff check apps/api`: all checks passed. |
| Ruff format status | FAIL | `.\.venv\Scripts\python -m ruff format --check apps/api`: 9 files would be reformatted. |
| Mypy app packages | PASS | `.\.venv\Scripts\python -m mypy apps/api/docscope_api apps/api/docscope_domain`: 54 files passed. |
| Mypy CI scope | FAIL | `.\.venv\Scripts\python -m mypy apps/api`: 21 errors across tests. |
| Full pytest | PASS | `177 passed, 5 warnings`. |
| Architecture boundary tests | PASS | Focused domain/persistence/jobs test run: 59 passed. |
| Celery report | PASS | Celery app imported; queues/routing/backpressure settings reported. |

## Database

| Check | Status | Evidence |
| --- | --- | --- |
| Alembic single head | PASS | `20260809_0003 (head)`. |
| Alembic current | PASS | `20260809_0003 (head)`. |
| Fresh database upgrade | NOT TESTED | Local persistent DB was used; no isolated fresh DB was created. |
| Historical migration frozen snapshots | PASS | P03 snapshot exists and tests pass. |

## Frontend

| Check | Status | Evidence |
| --- | --- | --- |
| Frontend lint | PASS | `npm.cmd run lint` passed. |
| Frontend format check | FAIL | `npm.cmd run format:check` found 9 files with style issues. |
| Frontend typecheck | PASS | `npm.cmd run typecheck` passed. |
| Frontend production build | PASS | `npm.cmd run build` passed outside sandbox. |

## Infra

| Check | Status | Evidence |
| --- | --- | --- |
| Docker Compose config | PASS | `docker compose config --quiet` passed with local config warning. |
| API image build | PASS | `docker compose build api web` built `ocr_tool-api:latest`. |
| Web image build | PASS | `docker compose build api web` built `ocr_tool-web:latest`. |
| API image non-root user | PASS | Docker inspect returned user `docscope`. |
| Web image non-root user | PASS | Docker inspect returned user `docscope`. |
| Production config fails safely on local defaults | PASS | `Settings()` in production with localhost DB failed validation. |
| Compose dependency health | PASS | Postgres, Redis, and MinIO were up healthy. |
| Full production-like compose app startup | NOT TESTED | Images were built; API/web containers were not started for a full smoke. |

## Security

| Check | Status | Evidence |
| --- | --- | --- |
| npm audit high | PASS | `npm.cmd audit --audit-level=high`: 0 vulnerabilities. |
| Tracked-file secret scan | PASS | No non-template tracked secrets found by targeted scan. |
| Authentication for hosted use | FAIL | Full auth/API-key enforcement is deferred. |
| Production local/default credential guard | PASS | Production settings reject local/default configuration. |
| Rate limiting | PASS | Optional in-process limiter exists. |
| Distributed rate limiting | NOT TESTED | Explicitly outside current implementation. |

## Product

| Check | Status | Evidence |
| --- | --- | --- |
| Trace exploration | PASS | Synthetic run list/detail/artifact/lineage succeeded. |
| Artifact inspection | PASS | Artifact detail succeeded; signed-url path was inspected but not used in E2E. |
| Evaluation | PASS | Public validation run produced passed/failed results and metrics. |
| Dataset/ground-truth management | PASS | Public API created dataset version, imported labels, and locked ground truth. |
| Experiment comparison | PARTIAL | Public compare worked only after direct evaluation-run status/item/metric mutation. |
| Replay/regression | PARTIAL | Public replay/regression worked only after direct evaluation-run evidence mutation. |
| AI diagnosis | PARTIAL | Public route returned structured failed analysis because runtime provider is unavailable. |
| Frontend workflow completeness | FAIL | UI only covers trace explorer and experiment comparison, with hardcoded landing project. |

## Final Gate

| Check | Status | Evidence |
| --- | --- | --- |
| Release blockers resolved | FAIL | RR-001, RR-003, RR-004 remain blockers; RR-002 blocks hosted/shared deployment. |
| Known limitations documented | PASS | See report and validation docs. |
| Final recommendation | FAIL | `NOT READY`. |

