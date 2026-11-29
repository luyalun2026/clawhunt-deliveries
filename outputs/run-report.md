# 运行报告（自动生成）

- 生成时间：2026-11-29T11:45:12
- 命令：`python verify.py`（内部 `pytest tests -q --junitxml=outputs/junit.xml`）
- pytest 汇总：`17 passed in 1.95s`；退出码 0
- 用例 17，通过 17，失败 0

| 验收分组 | 用例数 | 通过 | 失败 | 结论 |
|---|---|---|---|---|
| test_ac1_replay | 2 | 2 | 0 | 通过 |
| test_ac2_drift | 3 | 3 | 0 | 通过 |
| test_ac3_recovery | 4 | 4 | 0 | 通过 |
| test_ac4_challenge | 3 | 3 | 0 | 通过 |
| test_extra | 5 | 5 | 0 | 通过 |
| **合计** | **17** | **17** | **0** | **全部通过** |
