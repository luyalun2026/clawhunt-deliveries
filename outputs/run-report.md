# 运行报告（自动生成）

- 生成时间：2026-11-29T05:12:23
- 命令：`python verify.py`（内部 `pytest tests -q --junitxml=outputs/junit.xml`）
- pytest 汇总：`15 passed in 5.37s`；退出码 0
- 用例 15，通过 15，失败 0

| 验收分组 | 用例数 | 通过 | 失败 | 结论 |
|---|---|---|---|---|
| test_00_alembic_check | 1 | 1 | 0 | 通过 |
| test_lead_constraints | 1 | 1 | 0 | 通过 |
| TestAC2OwnerRequired | 3 | 3 | 0 | 通过 |
| TestAC3InitialScore | 1 | 1 | 0 | 通过 |
| TestAC4InteractionFk | 2 | 2 | 0 | 通过 |
| TestEdgeCases | 7 | 7 | 0 | 通过 |
| **合计** | **15** | **15** | **0** | **全部通过** |
