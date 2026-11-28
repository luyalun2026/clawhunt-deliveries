-- #2772 PG16 专属 DDL 参照（迁移按方言已生成）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 索引
CREATE INDEX ix_lead_org_status_due ON crm_lead (org_id, status, follow_up_due_at);
CREATE INDEX ix_lead_org_owner_status ON crm_lead (org_id, owner_user_id, status);
CREATE INDEX ix_lead_org_mobile ON crm_lead (org_id, mobile);
CREATE INDEX ix_lead_company_name_trgm ON crm_lead USING gin (company_name gin_trgm_ops);

-- crm_interaction.lead_id 补建外键（AC4，upgrade；downgrade 对称 DROP）
ALTER TABLE crm_interaction ADD CONSTRAINT fk_interaction_lead_id
  FOREIGN KEY (lead_id) REFERENCES crm_lead(id) ON DELETE SET NULL;

-- mobile 精确 E.164 正则（SQLite 端为近似 CHECK，PG 端可叠加）
ALTER TABLE crm_lead ADD CONSTRAINT ck_lead_mobile_e164_pg
  CHECK (mobile IS NULL OR mobile ~ '^\+[1-9][0-9]{5,14}$');
