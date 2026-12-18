# AgriRent Git Workflow & Branching Strategy

## 1. Branch Topology

AgriRent follows a structured, non-destructive two-long-lived-branch model (`main` and `develop`) paired with short-lived progressive `feature/*` branches:

```mermaid
gitGraph
    commit id: "ee184816 first commit"
    branch develop001
    checkout develop001
    branch develop
    checkout develop
    branch feature/phase1-architecture-docs
    commit id: "docs: architecture & specs"
    checkout develop
    merge feature/phase1-architecture-docs id: "PR #1 Phase 1 Docs"
    branch feature/cleanup-legacy-ml-mongo
    commit id: "chore: retire legacy ML & Mongo"
    checkout develop
    merge feature/cleanup-legacy-ml-mongo id: "PR #2 Legacy Cleanup"
    branch feature/phase2-db-prisma
    commit id: "feat: prisma sqlserver introspect"
    checkout develop
    merge feature/phase2-db-prisma id: "PR #3 Phase 2 DB"
    checkout main
    merge develop tag: "v1.0.0-alpha"
```

### Long-Lived & Baseline Branches

| Branch | Purpose | Protection & Rules |
| :--- | :--- | :--- |
| **`main`** | Production-ready releases only. | No direct commits. Updated solely via reviewed merge/PR from `develop` (or `hotfix/*` when production is live). **Never force-push.** |
| **`develop`** | Primary integration branch for all completed phases and features (created from baseline `develop001`). | No direct feature work. Updated via PRs from `feature/*` branches after lint, typecheck, and test checks pass. **Never force-push.** |
| **`develop001`** | Initial snapshot branch preserving the pre-Phase 1 baseline commit (`ee184816`) for historical comparison. | Read-only historical reference; do not delete or rewrite. |

---

## 2. Progressive `feature/*` Branch Naming

Every phase or discrete workstream starts from the latest `develop` and merges back into `develop` via Pull Request:

| Prefix | Usage | Examples |
| :--- | :--- | :--- |
| `feature/<phase>-<topic>` | Planned roadmap deliverables | `feature/phase1-architecture-docs`, `feature/phase2-db-prisma`, `feature/phase3-design-system-landing`, `feature/phase4-auth-rbac` |
| `chore/<topic>` or `feature/cleanup-<topic>` | Repository hygiene, dependency upgrades, legacy retirement | `feature/cleanup-legacy-ml-mongo` |
| `fix/<topic>` | Bug fixes targeting `develop` | `fix/booking-overlap-lock` |
| `hotfix/<topic>` | Urgent production fixes branched from `main`, merged back to both `main` and `develop` | `hotfix/razorpay-webhook-signature` |

### Branch Lifecycle Rules

1. **Always branch from `develop`**:
   ```powershell
   git checkout develop
   git pull origin develop
   git checkout -b feature/phase2-db-prisma
   ```
2. **Keep branches focused**: Each branch maps to one phase or coherent sub-slice (1–3 days of work or one agent worktree slice) so diffs stay reviewable.
3. **Never force-push (`git push --force`)** to `main`, `develop`, or shared `feature/*` branches. Use `git revert` for undoing merged commits on shared branches.
4. **Clean up merged branches**: Delete local and remote `feature/*` branches after their PR is merged into `develop`.

---

## 3. Pull Request (PR) & Review Policy

All changes land on `develop` through Pull Requests:

### Required Pre-PR Checks
- **Type Safety**: `tsc --noEmit` passes in both `backend/` and `frontend/`.
- **Lint & Formatting**: ESLint / Prettier pass with zero errors.
- **Database Safety**: Any Prisma update uses `npx prisma db pull` only; PRs containing `prisma/migrations/` or `db push` scripts are **rejected**.
- **Tests**: Unit and integration tests covering changed modules pass locally and in CI.
- **Secrets Scan**: Zero `.env` files, API keys, passwords, or private keys committed (`.gitignore` already excludes `.env`, `**/.env`, `.env.local`, `.env.*.local`).

### PR Template Checklist
- Summary of scope and roadmap phase reference (e.g., `Phase 4: Auth & RBAC`).
- Exact list of affected backend modules / frontend pages / `docs/` files.
- Verification evidence (commands run and observed output).
- Confirmation of no unapproved changes to `AgriRentDB` schema.

---

## 4. Commit Message Convention

AgriRent uses **Conventional Commits** (`<type>(<scope>): <imperative summary>`):

| Type | When to Use | Example |
| :--- | :--- | :--- |
| `docs` | Architecture, schema, API, security, roadmap documentation | `docs(phase1): add system architecture, git workflow, and development roadmap` |
| `feat` | New backend module, endpoint, UI page, or adapter | `feat(auth): implement refresh token family rotation and lockout` |
| `fix` | Defect fix | `fix(bookings): add UPDLOCK HOLDLOCK overlap guard in transaction` |
| `refactor` | Structural cleanup without behavior change | `refactor(frontend): migrate Welcome page to Tailwind + shadcn/ui` |
| `test` | Unit, integration, or E2E tests | `test(payments): add Razorpay webhook HMAC idempotency tests` |
| `chore` | Tooling, Vite migration, legacy removal, CI config | `chore(cleanup): remove legacy agrirent_ml, MongoDB backend, and CSV datasets` |

### Commit Hygiene
- Keep commits atomic (one logical change per commit).
- Never commit `node_modules/`, build artifacts (`dist/`, `frontend/build/`), `.env` files, or binary upload dumps (`Backend/uploads/`).
- When working with parallel agent worktrees, commit strictly inside your assigned file ownership boundary so coordinator merges remain conflict-free.

---

## 5. Dedicated Post-Phase 1 Legacy Cleanup Plan

Do **not** delete legacy prototype files during Phase 1 documentation. Once `feature/phase1-architecture-docs` is merged into `develop`, create a dedicated cleanup branch:

- **Branch**: `feature/cleanup-legacy-ml-mongo` (branched from `develop`).
- **Scope**:
  1. Remove `agrirent_ml/` (`api.py`, `train_*.py`, `.joblib` models, `retrain/`).
  2. Remove `frontend/back/` (legacy Python scripts and 150k synthetic CSVs in `frontend/back/data/`).
  3. Archive or remove legacy Express-MongoDB prototype files (`Backend/config/db.js`, `Backend/models/*.js`, `Backend/db_init.sql`, `Backend/uploads/` sample binaries, `Backend/middleware/authMiddleware.js`, `Backend/controllers/priceController.js`) as the new TypeScript backend scaffold is initialized.
  4. Remove client-side OpenWeatherMap / hardcoded crop logic prototypes (`frontend/src/api/weatherApi.js`, `frontend/src/api/cropLogic.js`, `frontend/src/components/PricePredictor.jsx`) once replaced by server-side `/api/v1` endpoints, or track their removal cleanly in the cleanup PR.
- **Verification**: Confirm `develop001` and `ee184816` remain intact in Git history if any legacy code ever needs inspection, while `develop` stays clean and free of dead ML/MongoDB artifacts.

---

## 6. Release & Environment Flow

1. **Feature Integration**: `feature/phaseN-*` -> PR -> `develop` (continuous integration & local SQL Server verification).
2. **Release Candidate**: Stabilize `develop`, run Phase 18 security/testing gates, update release notes.
3. **Production Release**: PR `develop` -> `main`, tag `vX.Y.Z` on `main`, deploy via Phase 19 AWS pipeline.
4. **Sync Back**: If any `hotfix/*` lands on `main`, immediately merge `main` back into `develop` so fixes are never lost.
