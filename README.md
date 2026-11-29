# 工单 #2960 · S2-IAM-007 TOTP 登录校验、防重放与一次性恢复码

服务层实现（SQLAlchemy 2 + pytest + freezegun 控时）。三接口行为与工单描述逐字对齐；令牌签发函数以可验签的最小 HMAC-JWT 桩提供（S2-INFRA 依赖以桩先行，对接点见 README）。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑，17 passed）

| 验收标准 | 实现 | 验证方式 |
|---|---|---|
| 1. 同一 TOTP 码第二次提交返回 401 | `last_used_step` 比较：命中步 ≤ 已用步即拒绝（replay） | tests/test_ac1_replay.py：同码二次提交拒绝 + auth_events 落 totp_fail(replay)；下一时间步新码正常通过 |
| 2. 偏差 30 秒的码通过、偏差 90 秒的码失败（freezegun） | ±1 时间步窗口（±30s）扫描 3 个候选步 | tests/test_ac2_drift.py：freezegun 固定时钟，-1 步 / +1 步通过，-3 步 / +2 步失败 |
| 3. 恢复码用过一次再 用 401；regenerate 后旧码全部失效 | 一次性恢复码（sha256 哈希落库，明文仅生成时返回一次） | tests/test_ac3_recovery.py：复用 401；regenerate 后逐条旧码 401、新码可用；regenerate 无当前 TOTP 码时 401 |
| 4. 同一 challenge 第 6 次尝试 401 且已作废 | attempts≥5 即置 voided，并计入账号失败计数 | tests/test_ac4_challenge.py：5 次错误后第 6 次（含正确码）拒绝，voided=1、fails≥5 |

## 二、接口清单

- `POST /api/iam/auth/totp/verify {challenge_id, code}`：challenge 存在性 → TTL（过期 401 且作废）→ 尝试计数（第 6 次 401 并作废 challenge）→ TOTP ±1 步校验 → last_used_step 防重放 → 签发令牌（amr=["pwd","otp"]）。auth_events 记 totp_success / totp_fail。
- `POST /api/iam/auth/recovery/verify {challenge_id, recovery_code}`：格式校验（xxxx-xxxx，去 0/O/1/l/I）→ 常数时间哈希比较 → 写 used_at → 剩余 <3 时响应带 `recovery_codes_low=true`。auth_events 记 recovery_used。
- `POST /api/iam/me/recovery-codes/regenerate`：需当前 TOTP 码（先走 TOTP 校验路径）；成功后旧码物理删除、生成 10 个新码，新码仅本次响应返回。

## 三、边界与取舍

- 格式非法码与错误码同等处理：401、计 challenge 尝试与账号失败（README 说明，测试断言）。
- challenge 过期（TTL 120s）后即使给正确码也 401（challenge_invalid）。
- 恢复码库中只存哈希（sha256）；明文不落库（test_recovery_plaintext_not_stored 断言）。
- user_recovery_codes 表含 user_id / code_hash / used_at；迁移在本单为桩形态（内存 SQLite 建模），合入 S2-INFRA 骨架时以 Alembic autogenerate 落地（对接点）。

## 四、复现

```bash
git clone --branch 2960 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总（17 passed）
python verify.py                     # 重新生成 outputs/
```

依赖：sqlalchemy、pytest、freezegun。`outputs/verify.json` 由 pytest junit 自动提取（17 passed / 0 failed / all_groups_passed=true），无手写数字。
