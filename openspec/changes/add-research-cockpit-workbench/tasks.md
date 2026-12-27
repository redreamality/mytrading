## 1. Template and application boundary

- [x] 1.1 Copy the Floatboat workbench template into `workbench/` and initialize a private local app identity.
- [x] 1.2 Record requirements, design decisions, verification commands and non-goals in the workbench app docs.
- [x] 1.3 Keep market data, Python environments and preview SQLite outside the exported package.

## 2. Read-only cockpit

- [x] 2.1 Add an append-only SQLite migration for run and artifact indexes.
- [x] 2.2 Implement repository scanning for sync verification, selection, decision, model portfolio, research and workspace hygiene.
- [x] 2.3 Expose validated overview, data-health and run-ledger API routes.
- [x] 2.4 Implement responsive overview, data health, research center and workspace hygiene views.

## 3. Verification

- [x] 3.1 Run template manifest, TypeScript and build checks with Node 22.
- [x] 3.2 Run workbench tests and skill consistency checks.
- [x] 3.3 Exercise the real preview, API persistence, stale-state display and 360px layout.
- [x] 3.4 Produce a `.fbworkbench` source package without preview data.
