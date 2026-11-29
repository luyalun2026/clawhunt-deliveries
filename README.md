# 【S4-FIN-015】会员空间平台 · 回款报表与驾驶舱回款指标接口（交付包 #2881）

## 一、架构与范围

本交付包实现「回款报表 + 驾驶舱回款指标」两套口径入口，**共用同一组口径函数
`compute_criteria()`**（结构上禁止各算一套）。报表接口与指标接口对应关系：

| 工单接口 | 本包对应实现 |
| --- | --- |
| `GET /api/finance/reports/collections?period=YYYY-MM&group_by=month\|sales_rep\|floor\|fee_type` | `finance_collections.py` → `compute_report()`（CLI `run --group-by ...`） |
| `GET /api/finance/metrics?period=YYYY-MM` | `compute_metrics_cached()`（Redis 语义缓存 10 分钟 + 核销主动失效） |
| 报表导出 xlsx | `export_report_xlsx()`（纯标准库最小 OOXML 写出） |

统一技术约定落实：金额以「分」存整数、全程无浮点金额（回款率用 `Fraction`
精确表示，输出层才转小数）；离线口径核心无第三方依赖（纯 Python 标准库），
FastAPI 路由层按统一技术约定使用 FastAPI（见「五·一」）；只用虚构测试数据，
不出现真实个人/企业信息；依赖的 S3-DASH（驾驶舱）、S2-IAM（身份/数据范围）用
接口桩预留（见「对接点」），未强行虚构其数据。

## 二、口径定义（口径库条目，实现在 `compute_criteria()`）

1. **应收** = 到期日在期间内的分期金额之和；waived 与 cancelled 不计入；押金单列、不计入应收。
2. **实收** = 期间内的核销金额（按核销日期归属期间；押金核销计入实收）。
3. **当期回款率** = 期间内到期且在期末前结清的金额 ÷ 期间应收（押金不参与分子分母）。
4. **逾期** = 期末时点 status=open 且到期日早于期末的分期（核销额只计「截止期末」，
   期后的核销不改变历史口径）；不含押金/waived/cancelled。
5. **账龄分布** = 逾期分期按「期末 − 到期日」分桶：1–30、31–60、61–90、90 天以上。
6. **缓存** = 指标结果缓存 10 分钟（`CACHE_TTL_SECONDS=600`）；核销或状态变化时
   由 `record_writeoff()` **主动失效**。
7. **数据权限** = 招商顾问只能查本人数据（对接点见下）。

## 三、验收标准逐条对应

| # | 验收标准 | 对应实现与测试 |
| --- | --- | --- |
| 1 | 构造 30 条分期与 20 条核销，5 项指标与手算期望表一致 | `finance_collections.py build` 生成 30+20（确定性、无随机）；手算期望表 `configs/expected.json`；测试 `test_five_metrics_match_expected_table`：应收 590000 分、实收 450000 分、回款率 360000/590000、逾期 260000 分 10 笔，逐项与手算一致 |
| 2 | waived、cancelled 与押金不计入回款率 | 口径第 1/3 条；测试 `test_waived_cancelled_deposit_excluded_from_rate`（i10 waived 20000、i11 cancelled 15000、i12 押金 25000 均不在应收与率内，押金单列 25000）、`test_waived_cancelled_never_overdue` |
| 3 | 指标接口与报表接口同一期间的数值完全一致 | 两者唯一数据源为 `compute_criteria()`；测试 `test_metrics_equal_report_same_period` 五项指标全等 + `test_group_sums_equal_total`（分组行合计=汇总）+ `test_criteria_is_single_source`（源码级断言） |
| 4 | 核销 1 笔后再次查询指标，缓存失效且数值更新 | `record_writeoff()` 主动 `invalidate_all()`；测试 `test_writeoff_invalidates_cache_and_updates_metrics`：二次查询命中缓存 → 核销 5000 分 → 未命中（缓存已失效）且实收恰好 +5000 |

全量测试：`python -m unittest test_finance_collections test_finance_api -v`
（离线口径 14 例 + FastAPI 路由层 5 例，共 19 例，退出码 0；`test_finance_api`
在未安装 fastapi/httpx 的环境自动跳过）。验证记录 `python finance_collections.py
verify` 写入 `outputs/verification-run.txt`。

## 四、样例数据与手算表（2026-06）

- `data/installments.json`：30 条分期（张/李/王/赵四位顾问 × A/B/C 楼层 ×
  会员费/工位费/会议室/增值服务/押金，含 paid/open/waived/cancelled 四态、
  3~8 月到期日分布，覆盖账龄四桶）。
- `data/writeoffs.json`：20 条核销（6 月 8 条 + 7 月 12 条；w19/w20 为 7 月核销，
  用于证明期后核销不改变 6 月口径）。
- `configs/expected.json`：五项指标的手算期望表 + 逐笔明细推导（`_hand_note`）。

## 五、运行方式

```bash
python finance_collections.py build        # 生成样例数据
python finance_collections.py run --period 2026-06 --group-by sales_rep --export-xlsx
python finance_collections.py verify       # 全量测试 + 验证记录，退出码判定
python -m unittest test_finance_collections -v   # 离线口径测试（纯标准库）
# FastAPI 路由层（统一技术约定后端框架）：
pip install fastapi uvicorn httpx          # 仅 API 层需要；口径测试无需
uvicorn finance_api:app --port 8000        # 两个接口见 finance_api.py
python -m unittest test_finance_api -v     # 路由层测试（TestClient）
```

产物：`outputs/report.json`、`outputs/metrics.json`、`outputs/report-2026-06.xlsx`、
`outputs/verification-run.txt`。

## 五·一、FastAPI 路由层（工单接口对应）

| 工单接口 | 路由 | 实现 |
| --- | --- | --- |
| `GET /api/finance/reports/collections?period=YYYY-MM&group_by=month\|sales_rep\|floor\|fee_type` | `finance_api.py → get_collections_report` | 调 `compute_report()`（同口径） |
| 报表导出 xlsx | `GET /api/finance/reports/collections/export.xlsx` | `export_report_xlsx()` |
| `GET /api/finance/metrics?keys=&period=` | `finance_api.py → get_metrics` | `compute_metrics_cached()`（缓存 10 分钟 + 核销主动失效），`from_cache` 字段可见 |

身份与数据范围：请求头 `X-Rep-Id` 为 IAM 用户标识（桩映射 rep-01→张顾问、
rep-02→李顾问），招商顾问只能查本人数据；period/group_by 合法性在入口 422 校验。
两接口唯一数据源仍是 `compute_criteria()`，禁止各算一套。

## 六、对接点（README 声明，按统一技术约定用桩先行）

1. **Redis**：内置真实 Redis 适配器 `RedisCache`（redis-py）——设环境变量
   `REDIS_URL` 后由 `make_cache()` 工厂自动启用：`get`/`setex`（TTL 600 秒）/
   `SCAN metrics:* + delete` 主动失效，与默认内存实现 `CacheStore` 语义严格一致
   （容量有界、线程安全、双检锁防并发重复计算）；`compute_metrics_cached`
   与 `record_writeoff` 无需改动。未设 `REDIS_URL` 或未装 redis-py 时回退
   内存实现（离线测试零依赖）。
2. **S2-IAM 数据范围**：`compute_report/metrics` 接受按 `sales_rep` 过滤的入参
   （CLI `run --group-by sales_rep` 已演示按顾问分组）；路由层以 `X-Rep-Id`
   请求头承接（`_IAM_STUB` 桩映射，见「五·一」），真实部署由 IAM 中间件
   注入 `current_rep` 后在入口过滤，口径函数不动。
3. **S3-DASH 驾驶舱**：`outputs/metrics.json` 的 JSON 结构即驾驶舱取数契约。
4. **持久化**：样例数据为 JSON 文件；生产按统一约定迁 PostgreSQL 16 +
   SQLAlchemy 2（分期/核销两表的字段在本包 dict 结构中已对齐）。

## 七、边界与已知限制

- xlsx 为最小 OOXML（单工作表、内联字符串），满足报表导出验收；复杂样式
  （合并单元格、图表）不在本单范围。
- 回款率输出为 float（由精确 `Fraction` 转换）；对账请以分子/分母整数为准。
- 本包只含回款口径，不含开票（同模块其他工单）。
