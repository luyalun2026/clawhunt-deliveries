"""调用日志存储（llm_call_log）：统一走 SQLAlchemy 2。

生产为 PostgreSQL 16（连接串取 IP_DB_URL 环境变量，如 postgresql+psycopg2://...）；
未配置时用内存 SQLite 同构方言跑测试，字段与 app/models.LlmCallLog 一一对应，
切换只换连接串，不改任何调用代码。
"""
from __future__ import annotations

import os
import threading
from typing import List, Optional

from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base, LlmCallLog


class CallLogStore:
    """生产连 PostgreSQL 16（IP_DB_URL）；缺省内存 SQLite 供测试与单机使用。"""

    def __init__(self, db_url: Optional[str] = None):
        self._lock = threading.Lock()
        self._last_id: Optional[int] = None
        url = db_url or os.environ.get("IP_DB_URL") or "sqlite://"
        kwargs = {"poolclass": StaticPool} if url.startswith("sqlite") else {}
        self.engine = create_engine(url, future=True, **kwargs)
        Base.metadata.create_all(self.engine)

    def record(self, field_group: str, prompt_version: str, model: str,
               attempt: int, ok: bool = False) -> int:
        with self._lock, Session(self.engine, future=True, expire_on_commit=False) as s:
            row = LlmCallLog(field_group=field_group, prompt_version=prompt_version,
                             model=model, attempt=attempt, parse_ok=bool(ok))
            s.add(row)
            s.commit()
            self._last_id = row.id
            return row.id

    def mark_last_ok(self) -> None:
        if self._last_id is None:
            return
        with self._lock, Session(self.engine, future=True) as s:
            s.execute(update(LlmCallLog)
                      .where(LlmCallLog.id == self._last_id)
                      .values(parse_ok=True))
            s.commit()

    def calls_for_group(self, field_group: str) -> List[dict]:
        with Session(self.engine, future=True) as s:
            rows = s.execute(
                select(LlmCallLog)
                .where(LlmCallLog.field_group == field_group)
                .order_by(LlmCallLog.id)
            ).scalars().all()
            return [r.public() for r in rows]

    def count(self) -> int:
        with Session(self.engine, future=True) as s:
            return s.execute(select(func.count()).select_from(LlmCallLog)).scalar_one()

    def close(self) -> None:
        self.engine.dispose()
