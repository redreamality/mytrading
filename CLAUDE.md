# Project Standards

## Architecture Principles
- SOLID, GRASP, YAGNI

## File Size Limits
- Source files: **hard limit 200 lines**. 210 lines acceptable only if splitting breaks cohesion; 300+ lines is never acceptable and must be split before committing.
- Test files: **hard limit 400 lines**.
- When approaching the limit, proactively split by SRP — extract types, helpers, or sub-components into separate files.

## Comments Policy
- Code is the single source of truth.
- Only comment to explain **why** something non-obvious exists (business constraints, cross-module contracts, workarounds).
- Never comment **what** code does — if the code isn't self-explanatory, rewrite the code.
- No docstrings that restate the function signature, no `# Create X` above `create_x()`, no section banners.

## File Naming
- File names must be specific and descriptive.
- Never use generic names like `helpers`, `utils`, `common`, `misc`, `shared`.
- Name files after what they contain — e.g., `mesh_status_info.py` not `mesh_helpers.py`.

## Tooling
- Python package manager: **uv**
- Language: **Chinese** for communication
