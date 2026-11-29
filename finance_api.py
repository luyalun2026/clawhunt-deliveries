"""S4-FIN-015 · FastAPI 路由层（任务统一技术约定：后端 FastAPI）。

两个接口共用 finance_collections.compute_criteria() 同一组口径函数，
禁止各算一套（与离线核心同源）。离线核心为纯标准库，口径测试无需本依赖；
仅 API 层需要 `pip install fastapi uvicorn`。

S2-IAM 用桩先行：请求头 X-Rep-Id 代表登录招商顾问身份（正式环境由 IAM
网关注入，对接点见 README 第六节），招商顾问只能查本人数据（rep_scope）。
"""
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query, Response

from finance_collections import (
    _PERIOD_RE,
    compute_metrics_cached,
    compute_report,
    export_report_xlsx,
    load_data,
)

app = FastAPI(title="finance collections API", version="1.0.0")
_ALLOWED_GROUP_BY = ("month", "sales_rep", "floor", "fee_type")
# S2-IAM 桩：X-Rep-Id 为 IAM 用户标识，映射到数据中的招商顾问名
# （正式环境由 IAM 服务提供，对接点见 README 第六节）。
_IAM_STUB = {"rep-01": "张顾问", "rep-02": "李顾问"}


def _rep_name(rep_id: Optional[str]) -> Optional[str]:
    if rep_id is None:
        return None
    name = _IAM_STUB.get(rep_id)
    if name is None:
        raise HTTPException(status_code=403, detail="未知招商顾问标识: %s" % rep_id)
    return name


def _check_period(period: str) -> None:
    if not _PERIOD_RE.match(period or ""):
        raise HTTPException(status_code=422, detail="period 必须为 YYYY-MM 格式")


@app.get("/api/finance/reports/collections")
def get_collections_report(
    period: str = Query(...),
    group_by: str = Query("month"),
    rep_id: Optional[str] = Header(None, alias="X-Rep-Id"),
):
    """报表接口：GET /api/finance/reports/collections?period=YYYY-MM&group_by=month|sales_rep|floor|fee_type"""
    _check_period(period)
    if group_by not in _ALLOWED_GROUP_BY:
        raise HTTPException(status_code=422,
                            detail="group_by 只允许 %s" % "|".join(_ALLOWED_GROUP_BY))
    installments, writeoffs = load_data()
    report = compute_report(installments, writeoffs, period,
                            group_by=group_by, rep_scope=_rep_name(rep_id))
    return {"code": 0, "data": report}


@app.get("/api/finance/reports/collections/export.xlsx")
def get_collections_xlsx(
    period: str = Query(...),
    group_by: str = Query("month"),
    rep_id: Optional[str] = Header(None, alias="X-Rep-Id"),
):
    """报表导出 xlsx（同一口径，export_report_xlsx 最小 OOXML）。"""
    _check_period(period)
    if group_by not in _ALLOWED_GROUP_BY:
        raise HTTPException(status_code=422,
                            detail="group_by 只允许 %s" % "|".join(_ALLOWED_GROUP_BY))
    installments, writeoffs = load_data()
    report = compute_report(installments, writeoffs, period,
                            group_by=group_by, rep_scope=_rep_name(rep_id))
    path = export_report_xlsx(report, "outputs/api-report-%s-%s.xlsx" % (period, group_by))
    with open(path, "rb") as f:
        payload = f.read()
    return Response(payload,
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition":
                             'attachment; filename="collections-%s-%s.xlsx"' % (period, group_by)})


@app.get("/api/finance/metrics")
def get_metrics(
    period: str = Query(...),
    keys: str = Query(""),
    rep_id: Optional[str] = Header(None, alias="X-Rep-Id"),
):
    """指标接口：GET /api/finance/metrics?keys=&period=（Redis 语义缓存 10 分钟）。"""
    _check_period(period)
    installments, writeoffs = load_data()
    result, from_cache = compute_metrics_cached(installments, writeoffs, period,
                                                rep_scope=_rep_name(rep_id))
    wanted = [k.strip() for k in keys.split(",") if k.strip()]
    if wanted:
        missing = [k for k in wanted if k not in result]
        if missing:
            raise HTTPException(status_code=422,
                                detail="未知指标 key: %s" % ",".join(missing))
        result = {k: result[k] for k in wanted}
    return {"code": 0, "data": result, "from_cache": from_cache}
