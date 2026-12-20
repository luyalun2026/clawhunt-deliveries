"""Order 1807 - Candidate H5 mock service.

Implements the shared interface contract v1 used by task 2/5.
All data is synthetic. No real personal information is stored or sent anywhere.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="1807 Candidate H5 Mock", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

CONSENT_VERSION = "v1.0-2026-11-02"
CONSENT_TEXT = (
    "本应用由 AI 助手协助收集求职信息。收集范围：姓名、手机号、所在城市、意向岗位、"
    "可工作时段、交通工具、紧急联系人。您可以随时查看、导出、更正或删除，"
    "也可以撤回授权；撤回后本地缓存与会话将被清空。"
)
STATE: dict[str, dict[str, Any]] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _token(value: str, salt: str) -> str:
    """Return a non-reversible display token; plaintext never leaves the client."""
    return salt + "_" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def _get(session_id: str) -> dict[str, Any]:
    if session_id not in STATE:
        raise HTTPException(status_code=404, detail="session not found")
    return STATE[session_id]


class SessionIn(BaseModel):
    source_channel: str = Field(min_length=1, max_length=64)


class ConsentIn(BaseModel):
    session_id: str
    accepted: bool
    version: str = Field(min_length=1)
    agreed_at: str = Field(min_length=1)


class ProfileIn(BaseModel):
    session_id: str
    name: str = Field(min_length=1, max_length=64)
    phone: str = Field(min_length=1, max_length=32)
    city: str = Field(min_length=1, max_length=64)
    desired_role: str = Field(min_length=1, max_length=64)
    available_time: str = Field(min_length=1, max_length=64)
    has_vehicle: bool = False
    emergency_contact: str = Field(min_length=1, max_length=64)


class BookingIn(BaseModel):
    session_id: str
    station_id: str
    slot: str


class ProfileUpdateIn(BaseModel):
    session_id: str
    fields: dict[str, Any]


class WithdrawIn(BaseModel):
    session_id: str


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "time": _now()}


@app.post("/api/v1/sessions")
def create_session(body: SessionIn) -> dict[str, Any]:
    session_id = "s_" + hashlib.sha256(
        (body.source_channel + _now()).encode("utf-8")
    ).hexdigest()[:16]
    STATE[session_id] = {
        "session_id": session_id,
        "source_channel": body.source_channel,
        "created_at": _now(),
        "consent": None,
        "profile": None,
        "booking": None,
    }
    return dict(STATE[session_id])


@app.get("/api/v1/sessions/{session_id}")
def read_session(session_id: str) -> dict[str, Any]:
    return dict(_get(session_id))


@app.get("/api/v1/consent/version")
def consent_version() -> dict[str, Any]:
    return {"version": CONSENT_VERSION, "text": CONSENT_TEXT, "ai_disclosure": True}


@app.post("/api/v1/consent")
def submit_consent(body: ConsentIn) -> dict[str, Any]:
    session = _get(body.session_id)
    session["consent"] = {
        "accepted": body.accepted,
        "version": body.version,
        "agreed_at": body.agreed_at,
        "submitted_at": _now(),
    }
    return dict(session["consent"])


@app.get("/api/v1/policies")
def policies(q: str = "") -> dict[str, Any]:
    topic = q.strip()
    return {
        "question": topic,
        "answer": (
            f"关于“{topic or '骑手招募政策'}”：本演示以合成数据说明政策问答结构。"
            "实际政策以客户发布的最新版本为准。"
        ),
        "citations": [
            {"source": "骑手招募政策 v3.2", "section": "2.1 报名条件", "updated_at": "2026-10-01"},
            {"source": "站点服务规范 v1.8", "section": "4.3 预约改期", "updated_at": "2026-09-15"},
        ],
        "ai_disclosure": True,
    }


@app.get("/api/v1/stations")
def stations(city: str = "武汉") -> dict[str, Any]:
    items = [
        {
            "id": "ST-WH-001",
            "name": "武昌水果湖服务站",
            "city": city,
            "distance_km": 1.8,
            "openings": 6,
            "slots": ["2026-12-22 10:00", "2026-12-22 14:00", "2026-12-23 09:30"],
        },
        {
            "id": "ST-WH-002",
            "name": "汉口江汉路服务站",
            "city": city,
            "distance_km": 3.4,
            "openings": 3,
            "slots": ["2026-12-22 11:00", "2026-12-23 15:00"],
        },
        {
            "id": "ST-WH-003",
            "name": "洪山光谷服务站",
            "city": city,
            "distance_km": 5.1,
            "openings": 9,
            "slots": ["2026-12-22 09:00", "2026-12-22 16:00", "2026-12-24 10:00"],
        },
    ]
    return {"city": city, "items": items}


@app.post("/api/v1/candidate/profile")
def save_profile(body: ProfileIn) -> dict[str, Any]:
    session = _get(body.session_id)
    if not session["consent"] or not session["consent"]["accepted"]:
        raise HTTPException(status_code=403, detail="consent required")
    profile = body.model_dump()
    profile["name_token"] = _token(body.name, "name")
    profile["phone_token"] = _token(body.phone, "phone")
    profile["updated_at"] = _now()
    session["profile"] = profile
    visible = {k: v for k, v in profile.items() if k not in ("name", "phone")}
    return visible


@app.get("/api/v1/me/profile")
def read_profile(session_id: str) -> dict[str, Any]:
    session = _get(session_id)
    profile = session.get("profile")
    if not profile:
        return {"profile": None, "rights": ["view", "export", "correct", "delete"]}
    visible = {k: v for k, v in profile.items() if k not in ("name", "phone")}
    return {"profile": visible, "rights": ["view", "export", "correct", "delete"]}


@app.put("/api/v1/me/profile")
def update_profile(body: ProfileUpdateIn) -> dict[str, Any]:
    session = _get(body.session_id)
    if not session.get("profile"):
        raise HTTPException(status_code=404, detail="profile not found")
    session["profile"].update(body.fields)
    session["profile"]["updated_at"] = _now()
    visible = {
        k: v for k, v in session["profile"].items() if k not in ("name", "phone")
    }
    return {"profile": visible, "updated_at": session["profile"]["updated_at"]}


@app.delete("/api/v1/me/profile")
def delete_profile(session_id: str) -> dict[str, Any]:
    session = _get(session_id)
    session["profile"] = None
    session["booking"] = None
    return {"deleted": True, "session_id": session_id}


@app.post("/api/v1/bookings")
def create_booking(body: BookingIn) -> dict[str, Any]:
    session = _get(body.session_id)
    if not session.get("profile"):
        raise HTTPException(status_code=403, detail="profile required")
    booking = {
        "result_code": "R1234",
        "station_id": body.station_id,
        "slot": body.slot,
        "booked_at": _now(),
        "reschedule_url": "#/booking?reschedule=1",
        "cancel_url": "#/booking?cancel=1",
    }
    session["booking"] = booking
    return booking


@app.get("/api/v1/bookings/{session_id}")
def read_booking(session_id: str) -> dict[str, Any]:
    session = _get(session_id)
    return session.get("booking") or {"booking": None}


@app.post("/api/v1/me/withdraw")
def withdraw(body: WithdrawIn) -> dict[str, Any]:
    session = _get(body.session_id)
    session["consent"] = None
    session["profile"] = None
    session["booking"] = None
    return {"withdrawn": True, "clear_client_cache": True}
