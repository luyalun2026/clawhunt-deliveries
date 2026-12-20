"""Contract tests for the shared interface contract v1 (order 1807)."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app, CONSENT_VERSION  # noqa: E402

client = TestClient(app)


def make_session(channel: str = "contract-test") -> str:
    r = client.post("/api/v1/sessions", json={"source_channel": channel})
    assert r.status_code == 200
    return r.json()["session_id"]


def accept(session_id: str) -> None:
    r = client.post(
        "/api/v1/consent",
        json={
            "session_id": session_id,
            "accepted": True,
            "version": CONSENT_VERSION,
            "agreed_at": "2026-12-20T10:00:00+08:00",
        },
    )
    assert r.status_code == 200
    assert r.json()["accepted"] is True


def fill_profile(session_id: str, name: str = "测试用户", phone: str = "13800000000"):
    return client.post(
        "/api/v1/candidate/profile",
        json={
            "session_id": session_id,
            "name": name,
            "phone": phone,
            "city": "武汉",
            "desired_role": "配送骑手",
            "available_time": "全天",
            "has_vehicle": True,
            "emergency_contact": "联系人甲",
        },
    )


def test_healthz():
    assert client.get("/healthz").json()["status"] == "ok"


def test_session_has_source_channel():
    sid = make_session("wechat-group")
    data = client.get(f"/api/v1/sessions/{sid}").json()
    assert data["source_channel"] == "wechat-group"
    assert data["consent"] is None


def test_consent_version_endpoint():
    data = client.get("/api/v1/consent/version").json()
    assert data["version"].startswith("v1.")
    assert data["ai_disclosure"] is True
    assert data["text"]


def test_consent_requires_version_and_time():
    sid = make_session("consent-check")
    r = client.post(
        "/api/v1/consent",
        json={"session_id": sid, "accepted": True, "version": "", "agreed_at": ""},
    )
    assert r.status_code == 422


def test_profile_blocked_without_consent():
    sid = make_session("no-consent")
    assert fill_profile(sid).status_code == 403


def test_profile_returns_tokens_not_plaintext():
    sid = make_session("token-check")
    accept(sid)
    r = fill_profile(sid, name="张三", phone="13900001111")
    assert r.status_code == 200
    body = r.json()
    assert body["name_token"].startswith("name_")
    assert body["phone_token"].startswith("phone_")
    assert "张三" not in str(body)
    assert "13900001111" not in str(body)


def test_policies_carry_citations():
    data = client.get("/api/v1/policies?q=预约改期").json()
    assert data["citations"]
    assert all(c["source"] and c["section"] for c in data["citations"])
    assert data["ai_disclosure"] is True


def test_stations_have_distance_openings_and_slots():
    data = client.get("/api/v1/stations?city=武汉").json()
    assert len(data["items"]) >= 3
    for item in data["items"]:
        assert item["distance_km"] > 0
        assert item["openings"] > 0
        assert item["slots"]


def test_booking_returns_result_code():
    sid = make_session("booking-check")
    accept(sid)
    fill_profile(sid)
    r = client.post(
        "/api/v1/bookings",
        json={"session_id": sid, "station_id": "ST-WH-001", "slot": "2026-12-22 10:00"},
    )
    assert r.status_code == 200
    assert r.json()["result_code"] == "R1234"
    assert client.get(f"/api/v1/bookings/{sid}").json()["station_id"] == "ST-WH-001"


def test_profile_rights_view_export_correct_delete():
    sid = make_session("rights-check")
    accept(sid)
    fill_profile(sid)
    assert client.get(f"/api/v1/me/profile?session_id={sid}").json()["rights"] == [
        "view", "export", "correct", "delete"
    ]
    r = client.put(
        "/api/v1/me/profile",
        json={"session_id": sid, "fields": {"desired_role": "站点骑手"}},
    )
    assert r.json()["profile"]["desired_role"] == "站点骑手"
    assert client.delete(f"/api/v1/me/profile?session_id={sid}").json()["deleted"] is True
    assert client.get(f"/api/v1/me/profile?session_id={sid}").json()["profile"] is None


def test_withdraw_clears_server_state():
    sid = make_session("withdraw-check")
    accept(sid)
    fill_profile(sid)
    r = client.post("/api/v1/me/withdraw", json={"session_id": sid})
    assert r.json()["clear_client_cache"] is True
    data = client.get(f"/api/v1/sessions/{sid}").json()
    assert data["consent"] is None and data["profile"] is None


def test_openapi_exposes_required_contract_paths():
    spec = client.get("/openapi.json").json()
    required = {
        "/api/v1/sessions",
        "/api/v1/consent",
        "/api/v1/policies",
        "/api/v1/stations",
        "/api/v1/candidate/profile",
        "/api/v1/bookings",
        "/api/v1/me/profile",
        "/api/v1/me/withdraw",
    }
    assert required.issubset(set(spec["paths"]))
