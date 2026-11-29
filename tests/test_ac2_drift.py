"""AC2：偏差 30 秒的码通过、偏差 90 秒的码失败（freezegun 控时）。"""
import pytest
from freezegun import freeze_time

from iam import service
from iam.service import seed_totp_code_for_test

BASE = "2026-11-29 12:00:00"


@pytest.fixture()
def env(session):
    user = "user-ac2"
    secret, _codes = service.enable_totp_and_recovery(session, user, "MFRGGZDFMZTWQ2LK")
    return user, secret


@freeze_time(BASE)
def test_offset_30s_passes(session, env):
    user, secret = env
    code = seed_totp_code_for_test(secret, step_offset=-1)  # 前一 30s 步
    ch = service.issue_challenge(session, user)
    resp, reason = service.verify_totp(session, ch.id, code)
    assert resp is not None and reason == "ok"


@freeze_time(BASE)
def test_offset_90s_fails(session, env):
    user, secret = env
    code = seed_totp_code_for_test(secret, step_offset=-3)  # 90 秒外
    ch = service.issue_challenge(session, user)
    resp, reason = service.verify_totp(session, ch.id, code)
    assert resp is None
    assert reason == "bad_code"


@freeze_time(BASE)
def test_future_offset_30s_passes_60s_fails(session, env):
    user, secret = env
    code = seed_totp_code_for_test(secret, step_offset=1)
    ch = service.issue_challenge(session, user)
    resp, _ = service.verify_totp(session, ch.id, code)
    assert resp is not None

    code2 = seed_totp_code_for_test(secret, step_offset=2)  # 未来 +60s 超窗
    ch2 = service.issue_challenge(session, user)
    resp2, reason2 = service.verify_totp(session, ch2.id, code2)
    assert resp2 is None and reason2 == "bad_code"
