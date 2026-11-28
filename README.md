# 工单 #2761 · S2-CRM-001 企业表 crm_company 模型与迁移

SQLAlchemy 2 模型（Mapped 写法）+ Alembic 迁移 + 约束测试。crm_company 是 CRM 其余 7 个对象的外键根。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. upgrade → downgrade → upgrade 往返成功，alembic check 零漂移 | migrations/versions/0001 | tests/test_00_alembic_check.py 进程内 `alembic check`；test_ac1_roundtrip_columns 断言 18 个业务/公共列齐全 |
| 2. 同 org 未删除企业相同 uscc 拒绝；软删除后可再插入 | uq_company_org_uscc（partial unique index, WHERE deleted_at IS NULL AND uscc IS NOT NULL） | TestAC2UsccPartialUnique 四个用例：拒绝 / 释放复用 / 跨 org 放行 / NULL 不受限 |
| 3. health_score 101/-1、lifecycle 非法值被 CHECK 拒绝 | ck_company_health_score + ck_company_lifecycle_enum + ck_company_staff_enum | TestAC3Checks 双向断言 |
| 4. name ILIKE 命中 GIN 三元组索引，EXPLAIN 输出贴 README | pg_trgm 扩展 + ix_company_name_trgm（PG 端 gin_trgm_ops） | test_pg_explain_hits_gin：PG16 下 EXPLAIN (COSTS OFF) 断言索引命中（本机无 PG16 时 skip 留痕，PG_DSN 设置后实跑） |

### EXPLAIN 复现（PG16）

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- 迁移已执行
EXPLAIN (COSTS OFF) SELECT * FROM crm_company WHERE name ILIKE '%示例%';
-- 预期计划行含 Index Scan using ix_company_name_trgm（Bitmap Index Scan on ix_company_name_trgm）
```

downgrade 只删除 ix_company_name_trgm 索引与表，**不 DROP EXTENSION pg_trgm**（迁移内注释与下方策略一致）。

## 二、字段表

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| name | varchar(200) | 否 | — | 企业全称 |
| short_name | varchar(50) | 是 | — | 简称 |
| uscc | varchar(18) | 是 | — | 统一社会信用代码；(org_id, uscc) 未删除部分唯一 |
| industry_code | varchar(8) | 是 | — | GB/T 4754-2017 门类字母+大类两位（如 I65）；应用层正则校验，PG 端另有 `^[A-T][0-9]{2}$` CHECK（pg_ddl.sql） |
| lifecycle_status | varchar(20) | 否 | prospect | prospect / signing / active / at_risk / churned |
| lifecycle_changed_at | timestamptz | 是 | — | 应用层在状态变更时更新 |
| health_score | smallint | 是 | — | CHECK 0-100 |
| health_score_at | timestamptz | 是 | — | 健康分更新时间 |
| staff_size | varchar(10) | 是 | — | s1_20 / s21_50 / s51_200 / s201_500 / s500_plus |
| owner_user_id | UUID | 是 | — | IAM 用户 id，不建跨模块外键 |
| merged_into_id | UUID FK→crm_company.id | 是 | — | 自引用合并 |

**索引**：uq_company_org_uscc（部分唯一）、ix_company_org_site_lifecycle、ix_company_org_owner、ix_company_name_trgm（PG，GIN trgm）。

## 三、枚举表

- LifecycleStatus：prospect / signing / active / at_risk / churned（crm/enums.py，varchar + CHECK 便于加值）
- StaffSize：s1_20 / s21_50 / s51_200 / s201_500 / s500_plus

## 四、公共字段与对接点

- 公共字段 mixin 在 crm/models/base.py（id UUID / org_id / site_id / created_at / created_by / updated_at / deleted_at 软删除）；平台骨架就绪后由骨架版本替换本文件，字段名一致即对接。
- crm/enums.py 统一枚举常量，后续 CRM 表直接复用。

## 五、双环境与复现

- 测试默认 SQLite 等价承载（部分唯一索引 / CHECK / PRAGMA 外键语义一致），克隆即跑；设 `PG_DSN` 自动切 PostgreSQL 16（pg_trgm / 正则 CHECK / GIN EXPLAIN 用例实跑）；PG16 专属 DDL 见 `pg_ddl.sql`。

```bash
git clone --branch 2761 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总
python verify.py                     # 重新生成 outputs/
```
