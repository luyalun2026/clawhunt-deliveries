# 运行报告（自动生成）

- 生成时间：2026-11-29T05:12:15
- 命令：`python verify.py`（内部 `pytest tests -q --junitxml=outputs/junit.xml`）
- pytest 汇总：`13 passed, 1 skipped in 3.44s`；退出码 0
- 用例 14，通过 14，失败 0

| 验收分组 | 用例数 | 通过 | 失败 | 结论 |
|---|---|---|---|---|
| test_00_alembic_check | 1 | 1 | 0 | 通过 |
| test_company_constraints | 1 | 1 | 0 | 通过 |
| TestAC2UsccPartialUnique | 4 | 4 | 0 | 通过 |
| TestAC3Checks | 3 | 3 | 0 | 通过 |
| TestAC4GinTrgm | 1 | 1 | 0 | 通过 |
| TestEdgeCases | 4 | 4 | 0 | 通过 |
| **合计** | **14** | **14** | **0** | **全部通过** |
