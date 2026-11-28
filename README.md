# 工单 #2173 · S5-INTEL-002 情报条目、标签与会员匹配表：模型与迁移

四表（intel_items / intel_tags / intel_item_tags / intel_item_matches）+ Pydantic v2 schema + 约束测试 + README 表关系图。测试数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. upgrade / downgrade 可逆，alembic check 零漂移 | migrations/versions/0001+0002 | tests/test_00_alembic_check.py 进程内 `alembic check`；test_ac1_roundtrip_tables 断言四表与 21 个条目列齐全 |
| 2. source_url 为空串或 NULL 写入失败 | source_url NOT NULL + ck_item_source_url_nonempty | TestAC2SourceUrl：NULL 拒绝 / 空串拒绝 / 合法放行 |
| 3. summary 超过 150 字写入被拒绝 | ck_item_summary_len（length <= 150） | TestAC3SummaryLength：151 字拒绝 / 150 字放行 |
| 4. 同一 item 与同一会员企业匹配记录重复被唯一约束拦截 | uq_match_item_company（item_id, member_company_id） | TestAC4MatchUnique：重复写入 IntegrityError |

## 二、表关系图（mermaid）

```mermaid
erDiagram
    intel_items ||--o{ intel_item_tags : has
    intel_tags ||--o{ intel_item_tags : labels
    intel_tags ||--o{ intel_tags : "parent_id 自引用"
    intel_items ||--o{ intel_item_matches : matches
    crm_company ||--o{ intel_item_matches : "member_company_id"
    intel_items {
        uuid source_id
        varchar_1000 source_url "NOT NULL 且非空串"
        jsonb body_sentences "句子序号+字符起止偏移"
        bigint simhash
        uuid dup_group_id
        bool is_primary "首发条目"
        varchar_20 item_type "4 档"
        varchar_150 summary "CHECK <=150 字"
        varchar_30 status "11 档"
        date deadline
    }
    intel_tags {
        varchar_64 code "唯一"
        varchar_20 dimension "5 档"
        uuid parent_id
        varchar_64 crm_tag_code
    }
    intel_item_tags {
        uuid item_id "FK"
        uuid tag_id "FK"
        varchar_10 source "ai/human"
        confidence "0-1 浮点"
    }
    intel_item_matches {
        uuid item_id "FK"
        uuid member_company_id "FK→crm_company"
        smallint score "CHECK 0-100"
        jsonb matched_tags
        uuid manager_id
        varchar_20 status "suggested/confirmed/removed"
        varchar_300 removed_reason "removed 时必填"
    }
```

## 三、约束与语义说明

- source_url：NOT NULL + CHECK 非空串（AC2 实测双向）。
- summary：CHECK length <= 150（AC3；PG16 端 length 与 SQLite 端语义一致）。
- 匹配去重：uq_match_item_company 唯一索引（AC4）。
- status/item_type/dimension/source 枚举一律 varchar + CHECK，便于后续加值。
- simhash：BigInteger（64 位指纹无损承载，测试含 2^62+12345）。
- body_sentences / key_conditions / matched_tags：JSONB（PG 原生，SQLite 端 JSON 等价，JSON 往返测试覆盖）。
- is_primary + dup_group_id：「同组首发」语义由应用层保证（同组至多一条 is_primary=true），
  不设跨行断言约束以免锁表；索引 ix_item_org_dup_group 支撑组内查询。
- confidence：0-1 浮点（Float 承载，CHECK BETWEEN 0 AND 1；Pydantic ge=0 le=1 双侧对齐）。

## 四、占位与接线点

- 0001 为占位 stub：crm_company（member_company_id 外键目标）。真实企业表迁移合入后：
  改 0001 的 down_revision 链接到真实链头、删除占位建表段；0002 的 batch 外键段落保留不动。
- intel/schemas.py：Pydantic v2 输入/输出 schema 与模型字段一一对应（边界在 schema 层先挡一道）。

## 五、双环境与复现

- 测试默认 SQLite 等价承载，克隆即跑；设 `PG_DSN` 自动切 PostgreSQL 16（JSONB 原生）；PG16 专属 DDL 见 `pg_ddl.sql`。

```bash
git clone --branch 2173 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总
python verify.py                     # 重新生成 outputs/
```
