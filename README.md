# 工单 #2190 · S3-MINI-046 活动报名域数据表：报名、电子票、签到模型与迁移

SQLAlchemy 2 模型（Mapped 写法）+ Alembic 迁移（含 downgrade）+ 约束/唯一性测试。活动主表 events 由工作台活动管理侧维护，本单以最小桩表提供 FK 根。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑，16 passed）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. upgrade → downgrade → upgrade 往返成功，alembic check 零漂移 | migrations/versions/0001_event_signup_domain.py | tests/test_00_alembic_check.py 进程内 `alembic check`（零漂移）+ test_ac1_roundtrip_columns 断言四表统一字段齐全 |
| 2. 同一会员对同一活动第二条有效报名拒绝；取消后可再报名 | uq_signup_active_member 部分唯一索引（WHERE status IN (pending_review,confirmed,waitlisted) AND deleted_at IS NULL） | TestAC2PartialUnique 六用例：confirmed 拒绝 / cancelled 释放再报成功 / waitlisted 同样拦截 / rejected 不拦截 / 换人换活动放行 / 软删除释放 |
| 3. event_checkins 同一 signup_id 二次插入失败 | uq_checkin_signup_id 唯一约束 | TestAC3CheckinUnique：二次签到 IntegrityError；method 非法值（sms）被 CHECK 拒绝 |
| 4. 三表含 7 统一字段；form_snapshot 不含 phone/email/wechat | CommonMixin + 表单快照样例 | test_ac1_roundtrip_columns 断言 7 字段；test_snapshot_no_contact_keys 断言键集无交集 |

## 二、表结构

**event_signups**：event_id / member_id / company_id（UUID, 非空）+ status（pending_review/confirmed/waitlisted/rejected/cancelled，CHECK）+ waitlist_seq（≥1 或 NULL）+ form_snapshot(JSON) + review_note / reviewed_by / reviewed_at + cancelled_at / cancel_reason + promoted_at。
索引：uq_signup_active_member（部分唯一）、ix_signup_event_status_seq (event_id, status, waitlist_seq)。

**event_tickets**：signup_id（唯一约束 uq_ticket_signup_id）+ ticket_no（varchar(12)，唯一 uq_ticket_ticket_no）+ token_version（默认 1）+ issued_at / revoked_at。

**event_checkins**：event_id + signup_id（唯一 uq_checkin_signup_id）+ ticket_id + method（qr/manual，CHECK ck_checkin_method_enum）+ operator_id + checked_in_at + device_note。索引 ix_checkin_event_id。

**events 桩表**：id + 统一字段 + title。活动管理侧迁移合入后删除桩表与 `crm/models/event.py::EventStub`，event_signups/event_checkins 的 event_id 外键指向不变（对接点）。

## 三、边界用例（tests/test_event_domain.py::TestBoundary）

- ticket_no 唯一冲突 → IntegrityError；ticket_no 长度约束按 SQLite 方言特性以列类型断言（varchar(12)），PG 端 DDL 另行强制。
- status 非法值（"accepted"）→ CHECK 拒绝；waitlist_seq=0 → CHECK 拒绝。
- waitlisted → confirmed 转正回填 promoted_at、清 waitlist_seq。

## 四、外键与 SQLite 说明

- conftest 挂 `PRAGMA foreign_keys=ON` 连接事件，FK 强制开启；测试先造 events 桩父行再插报名行。
- 迁移外键经 batch_alter_table 命名创建（SQLite 反射不保留约束名，env.py include_object 排除 FK 比对，反射断言由 AC 用例显式覆盖）。
- PG16 专属 DDL 见 `pg_ddl.sql`（JSONB、部分唯一索引、CHECK 同义实现）。

## 五、复现

```bash
git clone --branch 2190 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总（16 passed）
python verify.py                     # 重新生成 outputs/
```

`outputs/verify.json` 由 pytest junit 自动提取（16 passed / 0 failed / all_groups_passed=true），无手写数字。
