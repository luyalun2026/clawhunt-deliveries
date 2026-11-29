"""#2963 被测接口桩（测试环境）：会员列表 + 组合筛选 + 关键词搜索 + 深翻页。

用途：无网关凭据时本地起桩跑通 k6 全链路；延迟用 STUB_DELAY_MS 模拟负载。
数据 500 条虚构会员（seed 固定），20 页 × 25 条，第 20 页有数据。
"""
import os
import random
import time

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="members-list stub (fictional data)")

SEED = int(os.environ.get("STUB_SEED", "20261129"))
DELAY_MS = float(os.environ.get("STUB_DELAY_MS", "0"))

_rng = random.Random(SEED)
_SURNAME = ["王", "李", "张", "刘", "陈", "杨", "周", "吴"]
_GIVEN = ["测试甲", "测试乙", "测试丙", "测试丁", "测试戊"]
_INDUSTRY = ["I65", "F51", "C38", "G54", "L72"]
_LIFECYCLE = ["prospect", "signing", "active", "at_risk", "churned"]

MEMBERS = []
for i in range(500):
    name = f"示例{_rng.choice('甲乙丙丁戊己庚辛')}{_rng.choice(['科技', '贸易', '制造', '物流', '咨询'])}有限公司（虚构）"
    MEMBERS.append({
        "id": f"m-{i:04d}",
        "name": name,
        "contact_name": f"{_rng.choice(_SURNAME)}{_rng.choice(_GIVEN)}",
        "industry": _rng.choice(_INDUSTRY),
        "lifecycle_status": _rng.choice(_LIFECYCLE),
    })


@app.get("/api/crm/members")
def list_members(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    industry: str | None = None,
    lifecycle_status: str | None = None,
    keyword: str | None = None,
    search_in: str | None = None,
):
    if DELAY_MS:
        time.sleep(DELAY_MS / 1000.0)
    rows = MEMBERS
    if industry:
        rows = [m for m in rows if m["industry"] == industry]
    if lifecycle_status:
        rows = [m for m in rows if m["lifecycle_status"] == lifecycle_status]
    if keyword:
        kw = keyword.strip()
        if not kw:
            raise HTTPException(status_code=400, detail="keyword 不能为纯空白")
        if len(kw) > 256:
            raise HTTPException(status_code=400, detail="keyword 过长")
        if search_in == "contact":
            rows = [m for m in rows if kw in m["contact_name"]]
        else:
            rows = [m for m in rows if kw in m["name"]]
    start = (page - 1) * page_size
    chunk = rows[start:start + page_size]
    return {"list": chunk, "total": len(rows), "page": page, "page_size": page_size}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("STUB_PORT", "8077")))
