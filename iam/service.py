"""TOTP 校验、防重放与一次性恢复码 —— 服务层。

接口行为对齐工单：
- POST /api/iam/auth/totp/verify {challenge_id, code}
- POST /api/iam/auth/recovery/verify {challenge_id, recovery_code}
- POST /api/iam/me/recovery-codes/regenerate（需当前 TOTP 码）
"""
import hashlib
import hmac
import secrets
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import totp as T
from .models import (
    AccountFailCount,
    AuthEvent,
    Challenge,
    UserRecoveryCode,
    UserTotp,
    _uuid,
)

RECOVERY_LOW_THRESHOLD = 3


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _now() -> int:
    return int(time.time())


def _record_event(session: Session, user_id: str, event_type: str, detail: str = "") -> None:
    session.add(AuthEvent(user_id=user_id, event_type=event_type, at=_now(), detail=detail[:200]))


def _bump_fail(session: Session, user_id: str) -> None:
    row = session.get(AccountFailCount, user_id)
    if row is None:
        session.add(AccountFailCount(user_id=user_id, fails=1))
    else:
        row.fails += 1


def _get_challenge(session: Session, challenge_id: str) -> Challenge | None:
    return session.get(Challenge, challenge_id)


def _challenge_usable(ch: Challenge, now: int | None = None) -> bool:
    if ch is None or ch.voided:
        return False
    now = now if now is not None else _now()
    return now <= ch.expires_at


def _consume_attempt(session: Session, ch: Challenge) -> None:
    """每次尝试计数；超过上限即作废。返回是否仍可用由调用方判定。"""
    ch.attempts += 1
    if ch.attempts >= Challenge.MAX_ATTEMPTS:
        ch.voided = 1


def issue_challenge(session: Session, user_id: str, now: int | None = None) -> Challenge:
    """登录第一步（本单依赖以桩提供；测试用它造前置状态）。"""
    now = now if now is not None else _now()
    ch = Challenge(id=_uuid(), user_id=user_id, created_at=now, expires_at=now + Challenge.TTL_SECONDS)
    session.add(ch)
    return ch


def setup_totp(session: Session, user_id: str, secret_b32: str | None = None) -> str:
    row = session.get(UserTotp, user_id)
    secret_b32 = secret_b32 or T.b32_encode_secret()
    if row is None:
        session.add(UserTotp(user_id=user_id, secret_b32=secret_b32, last_used_step=-1))
    else:
        row.secret_b32 = secret_b32
    return secret_b32


def _totp_result(session: Session, user_id: str, code: str, now: int | None):
    """TOTP 校验公共路径；返回 (ok, hit_step, fail_reason)。"""
    now = now if now is not None else _now()
    row = session.get(UserTotp, user_id)
    if row is None:
        return False, None, "no_totp"
    step = T.verify_totp_code(row.secret_b32, code, float(now))
    if step is None:
        return False, None, "bad_code"
    if row.last_used_step is not None and step <= row.last_used_step:
        return False, step, "replay"
    return True, step, None


def _mark_step_used(session: Session, user_id: str, step: int) -> None:
    row = session.get(UserTotp, user_id)
    row.last_used_step = step


def _issue_tokens(session: Session, user_id: str, amr: list[str]) -> dict:
    """令牌签发函数（S2-INFRA 依赖以最小桩提供：可验签的对称 HMAC JWT 风格）。"""
    import json
    import base64 as b64

    header = b64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).rstrip(b"=")
    payload = b64.urlsafe_b64encode(
        json.dumps({"sub": user_id, "amr": amr, "iat": _now()}).encode()
    ).rstrip(b"=")
    signing_input = header + b"." + payload
    sig = hmac.new(b"stub-signing-key", signing_input, hashlib.sha256).digest()
    token = (signing_input + b"." + b64.urlsafe_b64encode(sig).rstrip(b"=")).decode()
    return {"access_token": token, "refresh_token": token + ".refresh", "amr": amr}


def verify_totp(session: Session, challenge_id: str, code: str, now: int | None = None) -> tuple[dict | None, str]:
    """返回 (成功响应, 失败原因)。失败原因：challenge_invalid / voided / too_many / bad_code / replay / no_totp。"""
    now = now if now is not None else _now()
    ch = _get_challenge(session, challenge_id)
    if not _challenge_usable(ch, now):
        return None, "challenge_invalid"
    user_id = ch.user_id
    if ch.voided:
        return None, "voided"

    ok, step, reason = _totp_result(session, user_id, code, now)
    _consume_attempt(session, ch)
    if ch.attempts >= Challenge.MAX_ATTEMPTS and not ok:
        ch.voided = 1
    if not ok:
        _record_event(session, user_id, "totp_fail", reason or "")
        if reason in ("bad_code", "replay"):
            _bump_fail(session, user_id)
        session.commit()
        return None, reason

    _mark_step_used(session, user_id, step)
    _record_event(session, user_id, "totp_success")
    session.commit()
    return _issue_tokens(session, user_id, amr=["pwd", "otp"]), "ok"


def enable_totp_and_recovery(
    session: Session, user_id: str, secret_b32: str | None = None
) -> tuple[str, list[str]]:
    """开启 TOTP 并生成 10 个恢复码；返回 (secret, codes)，恢复码明文仅本次返回。"""
    secret = setup_totp(session, user_id, secret_b32)
    codes = T.generate_recovery_codes(10)
    for c in codes:
        session.add(UserRecoveryCode(user_id=user_id, code_hash=_hash_code(c)))
    session.commit()
    return secret, codes


def remaining_recovery_codes(session: Session, user_id: str) -> int:
    return len(
        session.scalars(
            select(UserRecoveryCode).where(
                UserRecoveryCode.user_id == user_id, UserRecoveryCode.used_at.is_(None)
            )
        ).all()
    )


def verify_recovery(
    session: Session, challenge_id: str, recovery_code: str, now: int | None = None
) -> tuple[dict | None, str]:
    now = now if now is not None else _now()
    ch = _get_challenge(session, challenge_id)
    if not _challenge_usable(ch, now):
        return None, "challenge_invalid"
    user_id = ch.user_id
    _consume_attempt(session, ch)
    if ch.attempts >= Challenge.MAX_ATTEMPTS:
        ch.voided = 1

    if not T.recovery_code_valid_format(recovery_code or ""):
        _record_event(session, user_id, "totp_fail", "recovery_bad_format")
        _bump_fail(session, user_id)
        session.commit()
        return None, "bad_code"

    rows = session.scalars(
        select(UserRecoveryCode).where(
            UserRecoveryCode.user_id == user_id, UserRecoveryCode.used_at.is_(None)
        )
    ).all()
    matched = None
    for r in rows:
        if hmac.compare_digest(r.code_hash, _hash_code(recovery_code)):
            matched = r
            break
    if matched is None:
        _record_event(session, user_id, "totp_fail", "recovery_no_match")
        _bump_fail(session, user_id)
        session.commit()
        return None, "bad_code"

    matched.used_at = now
    _record_event(session, user_id, "recovery_used")
    left = remaining_recovery_codes(session, user_id)
    session.commit()
    resp = _issue_tokens(session, user_id, amr=["pwd", "recovery"])
    resp["recovery_codes_low"] = left < RECOVERY_LOW_THRESHOLD
    resp["remaining_recovery_codes"] = left
    return resp, "ok"


def regenerate_recovery_codes(
    session: Session, user_id: str, current_totp_code: str, now: int | None = None
) -> tuple[list[str] | None, str]:
    """需当前 TOTP 码；成功后旧码全部失效，新码仅本次返回。"""
    ok, _step, reason = _totp_result(session, user_id, current_totp_code, now)
    if not ok:
        _record_event(session, user_id, "totp_fail", f"regenerate_{reason}")
        session.commit()
        return None, reason or "bad_code"

    old = session.scalars(
        select(UserRecoveryCode).where(UserRecoveryCode.user_id == user_id)
    ).all()
    for r in old:
        session.delete(r)
    codes = T.generate_recovery_codes(10)
    for c in codes:
        session.add(UserRecoveryCode(user_id=user_id, code_hash=_hash_code(c)))
    _record_event(session, user_id, "totp_success", "regenerate")
    session.commit()
    return codes, "ok"


def seed_totp_code_for_test(secret_b32: str, step_offset: int = 0, now: int | None = None) -> str:
    """测试辅助：生成当前时间步（可偏移）的 6 位码。"""
    step = T.current_step(float(now) if now is not None else None) + step_offset
    return T._hotp(secret_b32, step)
