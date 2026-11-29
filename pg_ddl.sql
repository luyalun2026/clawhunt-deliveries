-- #2190 PG16 专属 DDL 参照（迁移按方言已生成，此处为审阅视图）

-- events 桩表（活动管理侧迁移合入后删除）
CREATE TABLE events (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL,
  site_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID,
  updated_at TIMESTAMPTZ DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  title VARCHAR(200) NOT NULL
);

CREATE TABLE event_signups (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL,
  site_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID,
  updated_at TIMESTAMPTZ DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  event_id UUID NOT NULL,
  member_id UUID NOT NULL,
  company_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'pending_review',
  waitlist_seq INTEGER,
  form_snapshot JSONB,
  review_note TEXT,
  reviewed_by UUID,
  reviewed_at TIMESTAMPTZ,
  cancelled_at TIMESTAMPTZ,
  cancel_reason TEXT,
  promoted_at TIMESTAMPTZ,
  CONSTRAINT ck_signup_status_enum CHECK (status IN ('pending_review','confirmed','waitlisted','rejected','cancelled')),
  CONSTRAINT ck_signup_waitlist_seq CHECK (waitlist_seq IS NULL OR waitlist_seq >= 1)
);

-- 部分唯一索引（AC2）：同一会员对同一活动仅一条有效报名
CREATE UNIQUE INDEX uq_signup_active_member ON event_signups (event_id, member_id)
  WHERE status IN ('pending_review','confirmed','waitlisted') AND deleted_at IS NULL;
CREATE INDEX ix_signup_event_status_seq ON event_signups (event_id, status, waitlist_seq);
ALTER TABLE event_signups ADD CONSTRAINT fk_signup_event_id FOREIGN KEY (event_id) REFERENCES events(id);

CREATE TABLE event_tickets (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL,
  site_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID,
  updated_at TIMESTAMPTZ DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  signup_id UUID NOT NULL,
  ticket_no VARCHAR(12) NOT NULL,
  token_version INTEGER NOT NULL DEFAULT 1,
  issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  revoked_at TIMESTAMPTZ,
  CONSTRAINT uq_ticket_signup_id UNIQUE (signup_id),
  CONSTRAINT uq_ticket_ticket_no UNIQUE (ticket_no)
);
ALTER TABLE event_tickets ADD CONSTRAINT fk_ticket_signup_id FOREIGN KEY (signup_id) REFERENCES event_signups(id);

CREATE TABLE event_checkins (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL,
  site_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID,
  updated_at TIMESTAMPTZ DEFAULT now(),
  deleted_at TIMESTAMPTZ,
  event_id UUID NOT NULL,
  signup_id UUID NOT NULL,
  ticket_id UUID NOT NULL,
  method VARCHAR(10) NOT NULL,
  operator_id UUID,
  checked_in_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  device_note VARCHAR(200),
  CONSTRAINT ck_checkin_method_enum CHECK (method IN ('qr','manual')),
  CONSTRAINT uq_checkin_signup_id UNIQUE (signup_id)
);
CREATE INDEX ix_checkin_event_id ON event_checkins (event_id);
ALTER TABLE event_checkins ADD CONSTRAINT fk_checkin_event_id FOREIGN KEY (event_id) REFERENCES events(id);
ALTER TABLE event_checkins ADD CONSTRAINT fk_checkin_signup_id FOREIGN KEY (signup_id) REFERENCES event_signups(id);
ALTER TABLE event_checkins ADD CONSTRAINT fk_checkin_ticket_id FOREIGN KEY (ticket_id) REFERENCES event_tickets(id);
