-- #2173 PG16 专属 DDL 参照（迁移按方言已生成；JSONB 为 PG 原生）
-- 唯一约束
CREATE UNIQUE INDEX uq_tag_code ON intel_tags (code);
CREATE UNIQUE INDEX uq_item_tag_pair ON intel_item_tags (item_id, tag_id, source);
CREATE UNIQUE INDEX uq_match_item_company ON intel_item_matches (item_id, member_company_id);

-- 索引
CREATE INDEX ix_item_org_status ON intel_items (org_id, status);
CREATE INDEX ix_item_org_dup_group ON intel_items (org_id, dup_group_id);
CREATE INDEX ix_item_tag_org_item ON intel_item_tags (org_id, item_id);
CREATE INDEX ix_match_org_item ON intel_item_matches (org_id, item_id);
CREATE INDEX ix_match_org_manager_status ON intel_item_matches (org_id, manager_id, status);

-- confidence：Float 承载 0-1 浮点（CHECK BETWEEN 0 AND 1）
