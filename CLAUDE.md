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

## Workflows

### autoresearch — 自驱动量化策略迭代
当用户要求 *"迭代量化策略"* / *"自驱动优化"* / *"反复回测找最佳参数"* / *"开 autoresearch loop"* 等指令时，**必须先读 `docs/autoresearch.md`**。该 doc 规定：
- walk-forward 评估协议（Dev1 / Dev2 / Holdout 三窗口）
- 决策准则（容忍带 + 一致性，不再"严格 ≥ baseline"）
- 白名单 / 黑名单（哪些文件能改、哪些不能）
- TSV 字段格式与决策记录
- **§11 lessons-learned**（已知无效杠杆 / 已知有效改进 / 已知过拟合模式 / 历史最佳）—— 每次新 LOOP 启动前必读，避免重复试错
- §10 失败保险机制（3 次连续 discard 强制反思）

任何涉及"反复回测、对比 sharpe、记录到 results.tsv"的工作流，按 `docs/autoresearch.md` 流程严格执行。每轮实验完成后必须 commit + (后台) push。
