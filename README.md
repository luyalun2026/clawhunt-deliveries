# 工单 #2779 · S2-CRM-007 合同表 crm_contract 模型与迁移

SQLAlchemy 2 模型（Mapped 写法）+ Alembic 迁移 + 约束测试。本迁移同时为 crm_membership.contract_id 补建外键。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. upgrade / downgrade 往返成功，alembic check 零漂移 | migrations/versions/0001+0002 | tests/test_00_alembic_check.py 进程内 `alembic check`；test_ac1_roundtrip_columns 断言 19 个业务列齐全 |
| 2. 同 org 未删除合同相同 contract_no 拒绝；软删除后可复用 | uq_contract_org_no（partial unique index, WHERE deleted_at IS NULL） | TestAC2ContractNoPartialUnique：拒绝 / 跨 org 放行 / 软删除释放复用 |
| 3. status=active 而 esign_status 不为 signed 被 CHECK 拒绝 | ck_contract_active_signed | TestAC3ActiveRequiresSigned：pending 拒绝 / signed 放行 / draft+not_started 放行 |
| 4. crm_membership.contract_id 外键 upgrade 后存在、downgrade 后移除 | 0002 batch 补建 fk_membership_contract_id | TestAC4MembershipFk：PRAGMA/反射断言 + downgrade 后消失 + 再 upgrade 恢复 |

## 二、字段表

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| contract_no | varchar(32) | 否 | — | 合同编号；(org_id, contract_no) 未删除部分唯一 |
| company_id | UUID FK→crm_company.id | 否 | — | 签约企业 |
| opportunity_id | UUID FK→crm_opportunity.id | 是 | — | 来源商机 |
| party_a_name / party_a_uscc | varchar(200) / varchar(18) | 是 | — | 甲方快照（签署时快照，企业改名不回写） |
| party_b_name / party_b_uscc | varchar(200) / varchar(18) | 是 | — | 乙方快照 |
| amount_fen | bigint | 否 | — | 合同总金额（分），CHECK > 0 |
| currency | char(3) | 否 | CNY | 固定 CNY（CHECK） |
| sign_date | date | 是 | — | 签署日期 |
| start_date / end_date | date | 是 | — | CHECK end >= start（容忍 NULL） |
| status | varchar(20) | 否 | draft | draft / active / expired / terminated |
| esign_status | varchar(20) | 否 | not_started | 7 档电子签状态 |
| esign_flow_id | varchar(64) | 是 | — | CHECK 长度 ≤ 64 |
| file_key | varchar(255) | 是 | — | 合同文件存储键 |
| terminated_at | timestamptz | 是 | — | |
| terminate_reason | varchar(200) | 是 | — | |
| merged_into_id | UUID FK→crm_contract.id | 是 | — | 自引用 |

**索引**：uq_contract_org_no（部分唯一）、ix_contract_org_company、ix_contract_org_status_end、ix_contract_org_esign。

## 三、状态枚举

- ContractStatus：draft / active / expired / terminated
- EsignStatus：not_started / pending / partially_signed / signed / rejected / expired / revoked
- 联动规则：status='active' ⇒ esign_status='signed'（CHECK 实施）；快照字段无触发器，改名不回写（测试覆盖）。

## 四、占位与接线点

- 0001 为占位 stub：crm_company / crm_opportunity / crm_membership（最小结构）。真实表迁移合入后：
  改 0001 的 down_revision 链接到真实链头、删除对应占位建表段；0002 的 batch 外键段落保留不动。
- crm_membership.contract_id 的外键（fk_membership_contract_id）由本迁移负责补建/移除。

## 五、双环境与复现

- 测试默认 SQLite 等价承载（CHECK / 部分唯一索引 / PRAGMA 外键校验语义一致），克隆即跑；设 `PG_DSN` 自动切 PostgreSQL 16；PG16 专属 DDL 见 `pg_ddl.sql`。

```bash
git clone --branch 2779 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总
python verify.py                     # 重新生成 outputs/
```
