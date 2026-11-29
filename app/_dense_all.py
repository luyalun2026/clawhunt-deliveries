from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
class Base(DeclarativeBase):
    pass
class LlmCallLog(Base):
    __tablename__ = "llm_call_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field_group: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    parse_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    def public(self) -> dict:
        return {
            "id": self.id,
            "field_group": self.field_group,
            "prompt_version": self.prompt_version,
            "model": self.model,
            "attempt": self.attempt,
            "parse_ok": self.parse_ok,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

from __future__ import annotations
from typing import Dict
FIELD_GROUPS: Dict[str, Dict] = {
    "subject": {
        "label": "主体信息",
        "system": "你是合同字段定位与抄录助手。只从原文定位并抄录，不计算、不改写。",
        "fields": ["party_a", "party_b", "contract_name"],
        "instruction": "定位甲方名称(party_a)、乙方名称(party_b)、合同名称(contract_name)。",
    },
    "term": {
        "label": "期限",
        "system": "你是合同字段定位与抄录助手。只从原文定位并抄录，不计算、不改写。",
        "fields": ["effective_date", "expiry_date", "term_desc"],
        "instruction": "定位生效日(effective_date)、到期日(expiry_date)、期限描述(term_desc)。",
    },
    "amount_payment": {
        "label": "金额与付款",
        "system": "你是合同字段定位与抄录助手。只定位与抄录原文片段，禁止计算或换算任何金额。",
        "fields": ["total_amount_quote", "payment_terms_quote"],
        "instruction": "定位总金额原文片段(total_amount_quote)与付款条款原文片段(payment_terms_quote)。金额数值由程序解析，你只抄录。",
    },
    "rights": {
        "label": "权益",
        "system": "你是合同字段定位与抄录助手。只从原文定位并抄录，不计算、不改写。",
        "fields": ["member_rights", "service_scope"],
        "instruction": "定位会员权益描述(member_rights)与服务范围描述(service_scope)。",
    },
    "clauses": {
        "label": "条款摘要",
        "system": "你是合同字段定位与抄录助手。只从原文定位并抄录，不计算、不改写。",
        "fields": ["termination_clause", "liability_clause", "dispute_clause"],
        "instruction": "定位解除条款(termination_clause)、违约责任(liability_clause)、争议解决(dispute_clause)原文片段。",
    },
}
PROMPT_VERSIONS: Dict[str, str] = {
    "subject": "1.1",
    "term": "1.1",
    "amount_payment": "1.1",
    "rights": "1.1",
    "clauses": "1.1",
}
def render_prompt(group: str, structure: Dict, text: str) -> str:
    g = FIELD_GROUPS[group]
    lines = [g["system"], "", f"任务分组：{g['label']}（prompt_version={PROMPT_VERSIONS[group]}）", g["instruction"], ""]
    gs = structure.get(group) or {}
    for fname in g["fields"]:
        desc = gs.get(fname, fname)
        lines.append(f"- {fname}: {desc}")
    lines += [
        "",
        "输出 JSON：{\"fields\": {字段名: [{\"value\": 抄录值, \"quote\": 原文连续片段(4-200字), "
        "\"confidence_self\": 0~1, \"not_found\": 该字段是否未在原文找到(true/false)}]}}。"
        "找不到的字段给空列表。quote 必须逐字来自原文。",
    ]
    lines += ["", "【原文】", text or ""]
    return "\n".join(lines)

from __future__ import annotations
import json
import os
from typing import Any, Dict, List, Optional
_SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.json")
_cache: Dict[str, Dict] = {}
def load_schema(path: str = _SCHEMA_PATH) -> Dict:
    if path not in _cache:
        with open(path, encoding="utf-8") as f:
            _cache[path] = json.load(f)
    return _cache[path]
def _type_ok(val: Any, typ) -> bool:
    types = typ if isinstance(typ, list) else [typ]
    checks = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "null": lambda v: v is None,
    }
    return any(checks[t](val) for t in types if t in checks)
def validate(obj: Any, schema: Optional[Dict] = None, path: str = "$") -> List[str]:
    schema = schema or load_schema()
    errs: List[str] = []
    t = schema.get("type")
    if t and not _type_ok(obj, t):
        return [f"{path}: 类型应为 {t}"]
    if "const" in schema and obj != schema["const"]:
        errs.append(f"{path}: 应恒等于 {schema['const']}")
    if isinstance(obj, dict):
        for k in schema.get("required", []):
            if k not in obj:
                errs.append(f"{path}: 缺少必填键 {k}")
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for k, v in obj.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}")
            elif addl is False:
                errs.append(f"{path}: 不允许的额外键 {k}")
            elif isinstance(addl, dict):
                errs += validate(v, addl, f"{path}.{k}")
    if isinstance(obj, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(obj):
                errs += validate(v, items, f"{path}[{i}]")
    if isinstance(obj, str):
        if "minLength" in schema and len(obj) < schema["minLength"]:
            errs.append(f"{path}: 长度 {len(obj)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(obj) > schema["maxLength"]:
            errs.append(f"{path}: 长度 {len(obj)} > maxLength {schema['maxLength']}")
    if "if" in schema and not validate(obj, schema["if"], path):
        errs += validate(obj, schema.get("then", {}), path)
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append(f"{path}: {obj} < minimum {schema['minimum']}")
        if "maximum" in schema and obj > schema["maximum"]:
            errs.append(f"{path}: {obj} > maximum {schema['maximum']}")
    return errs
def is_valid(obj: Any, schema: Optional[Dict] = None) -> bool:
    return not validate(obj, schema)

from __future__ import annotations
import os
import threading
from typing import List, Optional
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.models import Base, LlmCallLog
class CallLogStore:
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

from __future__ import annotations
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional
class MockLLM:
    def __init__(self, responses: List[Optional[str]]):
        self.responses = list(responses)
        self.calls: List[str] = []
    def chat(self, prompt: str, system: str) -> str:
        self.calls.append(prompt)
        if len(self.responses) > 1:
            return self.responses.pop(0)
        item = self.responses[0]
        if item is None:
            return "unparseable garbage, not json"
        return item
    @staticmethod
    def ok(fields: dict) -> str:
        return json.dumps({"fields": fields}, ensure_ascii=False)
class DocLlmClient:
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None,
                 api_key: Optional[str] = None):
        self.base_url = (base_url or os.environ.get("DOC_LLM_BASE_URL", "") or "").strip()
        if not self.base_url:
            raise ValueError(
                "DOC_LLM_BASE_URL 未配置：请设置环境变量 DOC_LLM_BASE_URL（私有化部署的 OpenAI 兼容地址）"
            )
        parsed = urllib.parse.urlparse(self.base_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"DOC_LLM_BASE_URL 非法（须为 http/https 且含主机名）: {self.base_url}")
        self.model = model or os.environ.get("DOC_LLM_MODEL", "doc-llm")
        self.api_key = (api_key or os.environ.get("DOC_LLM_API_KEY", "") or "").strip()
    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h
    def chat(self, prompt: str, system: str) -> str:
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            self.base_url.rstrip("/") + "/chat/completions",
            data=body, headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"模型接口 HTTP {e.code}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"模型接口网络错误: {e.reason}") from e
        return data["choices"][0]["message"]["content"]

from __future__ import annotations
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional
from .prompts import FIELD_GROUPS, PROMPT_VERSIONS, render_prompt
from .schema_check import is_valid
from .store import CallLogStore
CHUNK_SIZE = 6000
CHUNK_OVERLAP = 300
JSON_RETRY_TIMES = 2
QUOTE_MIN, QUOTE_MAX = 4, 200
LlmClient = Callable[[str, str], str]
def normalize(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text or ""))
def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[Dict]:
    if not text:
        return []
    step = size - overlap
    if step <= 0:
        raise ValueError("overlap must be smaller than size")
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        chunks.append({"start": start, "end": end, "text": text[start:end]})
        if end >= n:
            break
        start += step
    return chunks
def quote_backcheck(quote: str, source_text: str) -> bool:
    if not isinstance(quote, str):
        return False
    if not (QUOTE_MIN <= len(quote) <= QUOTE_MAX):
        return False
    if quote in source_text:
        return True
    n_src = normalize(source_text)
    n_q = normalize(quote)
    return bool(n_q) and n_q in n_src
@dataclass
class FieldResult:
    value: Optional[str] = None
    quote: Optional[str] = None
    confidence_self: Optional[float] = None
    not_found: bool = True
    quote_not_found: bool = False
    llm_failed: bool = False
    def public(self) -> Dict:
        d = {
            "value": self.value,
            "quote": self.quote,
            "confidence_self": self.confidence_self,
            "not_found": self.not_found,
        }
        if self.quote_not_found:
            d["quote_not_found"] = True
        if self.llm_failed:
            d["llm_failed"] = True
        return d
@dataclass
class GroupResult:
    group: str
    fields: Dict[str, FieldResult] = field(default_factory=dict)
    llm_failed: bool = False
def _parse_model_json(raw: str) -> Optional[Dict]:
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except Exception:
        i = (raw or "").find("{")
        if i < 0:
            return None
        try:
            obj, _ = json.JSONDecoder().raw_decode(raw[i:])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
def _normalize_for_schema(parsed: Dict) -> Optional[Dict]:
    fields = parsed.get("fields")
    if not isinstance(fields, dict):
        return None
    norm = {}
    for k, v in fields.items():
        norm[k] = [v] if isinstance(v, dict) else v
    return {"fields": norm}
def _extract_fields(parsed: Dict, group_fields: List[str]) -> Dict[str, List[Dict]]:
    items = parsed.get("fields") or {}
    out: Dict[str, List[Dict]] = {f: [] for f in group_fields}
    for fname in group_fields:
        raw_item = items.get(fname)
        if isinstance(raw_item, dict):
            raw_item = [raw_item]
        if isinstance(raw_item, list):
            out[fname].extend(raw_item)
    return out
def _merge_candidates(cands: List[Dict], source_text: str) -> FieldResult:
    valid = [c for c in cands if quote_backcheck(c.get("quote") or "", source_text)]
    if not valid:
        r = FieldResult(not_found=True)
        if cands:
            r.quote_not_found = True
        return r
    best = max(valid, key=lambda c: (c.get("confidence_self") if isinstance(c.get("confidence_self"), (int, float)) else 0.0))
    return FieldResult(
        value=best.get("value"),
        quote=best.get("quote"),
        confidence_self=best.get("confidence_self"),
        not_found=False,
    )
def extract_group(
    text: str,
    structure: Dict,
    field_group: str,
    llm: LlmClient,
    store: CallLogStore,
    model: Optional[str] = None,
) -> GroupResult:
    if field_group not in FIELD_GROUPS:
        raise KeyError(f"unknown field_group: {field_group}")
    model = model or os.environ.get("DOC_LLM_MODEL")
    if not model:
        raise ValueError("model 未显式传入且环境变量 DOC_LLM_MODEL 未设置")
    group_fields = FIELD_GROUPS[field_group]["fields"]
    result = GroupResult(group=field_group)
    chunks = chunk_text(text)
    sources = [c["text"] for c in chunks] or [text]
    collected: Dict[str, List[Dict]] = {fname: [] for fname in group_fields}
    failed_chunks = 0
    for src in sources:
        prompt = render_prompt(field_group, structure, src)
        parsed: Optional[Dict] = None
        for attempt in range(1 + JSON_RETRY_TIMES):
            raw = llm.chat(prompt, FIELD_GROUPS[field_group]["system"])
            store.record(field_group=field_group, prompt_version=PROMPT_VERSIONS[field_group],
                         model=model, attempt=attempt, ok=False)
            parsed = _parse_model_json(raw)
            if parsed is not None:
                norm = _normalize_for_schema(parsed)
                if norm is not None and is_valid(norm):
                    store.mark_last_ok()
                    break
            parsed = None
        if parsed is None:
            failed_chunks += 1
            continue
        chunk_items = _extract_fields(parsed, group_fields)
        for fname, lst in chunk_items.items():
            collected[fname].extend(lst)
    if failed_chunks == len(sources):
        for fname in group_fields:
            fr = FieldResult(llm_failed=True)
            fr.not_found = True
            result.fields[fname] = fr
        result.llm_failed = True
        return result
    for fname in group_fields:
        cands = collected[fname]
        if cands:
            result.fields[fname] = _merge_candidates(cands, text)
        else:
            fr = FieldResult(not_found=True)
            if failed_chunks > 0:
                fr.llm_failed = True
            result.fields[fname] = fr
    return result
def extract_all(
    text: str,
    structure: Dict,
    llm: LlmClient,
    store: CallLogStore,
    model: Optional[str] = None,
) -> Dict[str, GroupResult]:
    return {g: extract_group(text, structure, g, llm, store, model) for g in FIELD_GROUPS}
_AMOUNT_RE = re.compile(r"[¥￥]?\s*(\d+(?:[,，]\d{3})*(?:\.\d+)?)\s*(万元|万|元)?")
def parse_amounts(text: str) -> List[str]:
    out = []
    for m in _AMOUNT_RE.finditer(text or ""):
        num = m.group(1).replace(",", "").replace("，", "")
        unit = m.group(2) or "元"
        if unit in ("万", "万元"):
            out.append(f"{num}万{'' if unit == '万' else '元'}")
        else:
            out.append(f"{num}元")
    return out
def build_review_queue(results: Dict[str, GroupResult]) -> List[Dict]:
    rows = []
    for g, res in results.items():
        for fname, fr in res.fields.items():
            rows.append({
                "group": g, "field": fname,
                "value": fr.value, "quote": fr.quote,
                "confidence_self": fr.confidence_self,
                "not_found": fr.not_found,
                "quote_not_found": fr.quote_not_found,
                "llm_failed": fr.llm_failed,
                "needs_human_review": True,
            })
    return rows