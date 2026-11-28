# 运行报告（自动生成）

- 生成时间：2026-11-29T05:12:32
- 命令：`python verify.py`（内部 `pytest tests -q --junitxml=outputs/junit.xml`）
- pytest 汇总：`19 passed in 6.53s`；退出码 0
- 用例 19，通过 19，失败 0

| 验收分组 | 用例数 | 通过 | 失败 | 结论 |
|---|---|---|---|---|
| test_00_alembic_check | 1 | 1 | 0 | 通过 |
| test_contract_constraints | 1 | 1 | 0 | 通过 |
| TestAC2ContractNoPartialUnique | 3 | 3 | 0 | 通过 |
| TestAC3ActiveRequiresSigned | 3 | 3 | 0 | 通过 |
| TestAC4MembershipFk | 2 | 2 | 0 | 通过 |
| TestEdgeCases | 9 | 9 | 0 | 通过 |
| **合计** | **19** | **19** | **0** | **全部通过** |
