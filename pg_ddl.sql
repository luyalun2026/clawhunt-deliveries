-- #2779 PG16 专属 DDL 参照（迁移按方言已生成）
-- 部分唯一索引
CREATE UNIQUE INDEX uq_contract_org_no ON crm_contract (org_id, contract_no)
  WHERE deleted_at IS NULL;

-- 索引
CREATE INDEX ix_contract_org_company ON crm_contract (org_id, company_id);
CREATE INDEX ix_contract_org_status_end ON crm_contract (org_id, status, end_date);
CREATE INDEX ix_contract_org_esign ON crm_contract (org_id, esign_status);

-- crm_membership.contract_id 补建外键（AC4，upgrade；downgrade 对称 DROP）
ALTER TABLE crm_membership ADD CONSTRAINT fk_membership_contract_id
  FOREIGN KEY (contract_id) REFERENCES crm_contract(id);
