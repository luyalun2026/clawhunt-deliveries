import uuid

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


class Challenge(Base):
    """登录第一步产生的 challenge：TTL、尝试计数、作废状态。"""

    __tablename__ = "challenges"
    id = sa.Column(sa.String(36), primary_key=True, default=_uuid)
    user_id = sa.Column(sa.String(36), nullable=False, index=True)
    created_at = sa.Column(sa.Integer, nullable=False)  # unix 秒
    expires_at = sa.Column(sa.Integer, nullable=False)
    attempts = sa.Column(sa.Integer, nullable=False, default=0)
    voided = sa.Column(sa.Integer, nullable=False, default=0)  # 0/1

    MAX_ATTEMPTS = 5
    TTL_SECONDS = 120


class UserTotp(Base):
    __tablename__ = "user_totp"
    user_id = sa.Column(sa.String(36), primary_key=True)
    secret_b32 = sa.Column(sa.String(64), nullable=False)
    last_used_step = sa.Column(sa.Integer, nullable=False, default=-1)


class UserRecoveryCode(Base):
    __tablename__ = "user_recovery_codes"
    id = sa.Column(sa.String(36), primary_key=True, default=_uuid)
    user_id = sa.Column(sa.String(36), nullable=False, index=True)
    code_hash = sa.Column(sa.String(64), nullable=False)
    used_at = sa.Column(sa.Integer)  # unix 秒；NULL=未使用


class AuthEvent(Base):
    __tablename__ = "auth_events"
    id = sa.Column(sa.String(36), primary_key=True, default=_uuid)
    user_id = sa.Column(sa.String(36), nullable=False, index=True)
    event_type = sa.Column(sa.String(20), nullable=False)  # totp_success / totp_fail / recovery_used
    at = sa.Column(sa.Integer, nullable=False)
    detail = sa.Column(sa.String(200))


class AccountFailCount(Base):
    """账号级失败计数（challenge 作废时累加）。"""

    __tablename__ = "account_fail_counts"
    user_id = sa.Column(sa.String(36), primary_key=True)
    fails = sa.Column(sa.Integer, nullable=False, default=0)
