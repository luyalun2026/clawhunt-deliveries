-- #2761 PG16 专属 DDL 参照（迁移按方言已生成，此处为审阅视图）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 部分唯一索引
CREATE UNIQUE INDEX uq_company_org_uscc ON crm_company (org_id, uscc)
  WHERE deleted_at IS NULL AND uscc IS NOT NULL;

-- 普通索引
CREATE INDEX ix_company_org_site_lifecycle ON crm_company (org_id, site_id, lifecycle_status);
CREATE INDEX ix_company_org_owner ON crm_company (org_id, owner_user_id);

-- name GIN 三元组索引（AC4）
CREATE INDEX ix_company_name_trgm ON crm_company USING gin (name gin_trgm_ops);

-- 行业代码精确格式（仅 PG 端）
ALTER TABLE crm_company ADD CONSTRAINT ck_company_industry_fmt
  CHECK (industry_code ~ '^[A-T][0-9]{2}$');

-- EXPLAIN 验证（AC4）
-- EXPLAIN (COSTS OFF) SELECT * FROM crm_company WHERE name ILIKE '%示例%';
-- 预期：Bitmap Index Scan on ix_company_name_trgm
