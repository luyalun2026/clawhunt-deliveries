# 运行报告（自动生成）

- 生成时间：2026-11-29T11:39:43
- 命令：`python verify.py`（内部 `pytest tests -q --junitxml=outputs/junit.xml`）
- pytest 汇总：`16 passed in 5.26s`；退出码 0
- 用例 16，通过 16，失败 0

| 验收分组 | 用例数 | 通过 | 失败 | 结论 |
|---|---|---|---|---|
| test_00_alembic_check | 2 | 2 | 0 | 通过 |
| TestAC2PartialUnique | 6 | 6 | 0 | 通过 |
| TestAC3CheckinUnique | 2 | 2 | 0 | 通过 |
| TestAC4Snapshot | 1 | 1 | 0 | 通过 |
| TestBoundary | 5 | 5 | 0 | 通过 |
| **合计** | **16** | **16** | **0** | **全部通过** |
