# 工单 #2772 · S2-CRM-005 线索表 crm_lead 模型与迁移

SQLAlchemy 2 模型（Mapped 写法）+ Alembic 迁移 + 约束测试。本迁移同时为 crm_interaction.lead_id 补建外键（ON DELETE SET NULL）。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. upgrade / downgrade 往返成功，alembic check 零漂移 | migrations/versions/0001+0002 | tests/test_00_alembic_check.py 进程内 `alembic check`；test_ac1_roundtrip_columns 断言 17 个业务列齐全 |
| 2. status=assigned 且 owner_user_id 为空被 CHECK 拒绝 | ck_lead_owner_required | TestAC2OwnerRequired 三向：拒绝 / 带 owner 放行 / new 不要求 owner |
| 3. initial_score -1 或 101 被拒绝 | ck_lead_initial_score（BETWEEN 0 AND 100） | TestAC3InitialScore 双向 + 边界 0/100 放行 |
| 4. crm_interaction.lead_id 外键 upgrade 后存在、downgrade 后移除 | 0002 batch 补建 fk_interaction_lead_id（ON DELETE SET NULL） | TestAC4InteractionFk：PRAGMA/反射断言 + downgrade 后消失 + 再 upgrade 恢复 |

## 二、字段表

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| source | varchar(20) | 否 | other | 8 档来源枚举 |
| source_detail | varchar(200) | 是 | — | 活动编号、推荐企业 id 等 |
| company_name | varchar(200) | 否 | — | 企业名称原文；PG 端 GIN trgm 索引 |
| contact_name | varchar(50) | 是 | — | |
| mobile | varchar(16) | 是 | — | 近似 E.164：首字符 + 且长度 7-16（双方言 CHECK）；PG 端精确正则见 pg_ddl.sql |
| demand_summary | text | 是 | — | 需求描述 |
| initial_score | smallint | 是 | — | CHECK 0-100 |
| owner_user_id | UUID | 是 | — | 状态进入 assigned/contacting/qualified/converted 后必填（CHECK） |
| status | varchar(20) | 否 | new | 7 档状态枚举 |
| assigned_at / first_contacted_at | timestamptz | 是 | — | |
| follow_up_due_at | timestamptz | 是 | — | 跟进时限 |
| disqualify_reason | varchar(20) | 是 | — | 5 档枚举 |
| company_id / contact_id | UUID FK | 是 | — | 匹配或转化后回填 |
| converted_opportunity_id | UUID | 是 | — | **只建列**，外键由商机表迁移补建（对接点） |
| merged_into_id | UUID FK→crm_lead.id | 是 | — | 自引用 |

**索引**：ix_lead_org_status_due、ix_lead_org_owner_status、ix_lead_org_mobile、ix_lead_company_name_trgm（PG，GIN trgm）。

## 三、状态与来源枚举

- LeadStatus：new / assigned / contacting / qualified / converted / disqualified / recycled
- LeadSource：website_form / mini_program / event / referral / walk_in / partner / outbound / other
- DisqualifyReason：no_demand / unreachable / duplicate / competitor / other

## 四、占位与接线点

- 0001 为占位 stub：crm_company / crm_contact / crm_interaction（最小结构）。真实表迁移合入后：
  改 0001 的 down_revision 链接到真实链头、删除对应占位建表段；0002 的 batch 外键段落保留不动。
- crm_interaction.lead_id 的外键（fk_interaction_lead_id，ON DELETE SET NULL）由本迁移负责补建/移除。
- crm_lead.converted_opportunity_id 只建列；外键由 crm_opportunity 迁移补建（参考 #2771 的做法）。

## 五、双环境与复现

- 测试默认 SQLite 等价承载（CHECK / PRAGMA 外键校验 / 索引语义一致），克隆即跑；设 `PG_DSN` 自动切 PostgreSQL 16；PG16 专属 DDL 见 `pg_ddl.sql`。

```bash
git clone --branch 2772 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总
python verify.py                     # 重新生成 outputs/
```
