# 工单 #2963 · S4-PERF-002 k6 压测脚本：会员列表、筛选与搜索

k6 v2.4.0 实测通过。脚本覆盖 4 类请求 + P95/错误率阈值（abortOnFail）；附一次真实测试环境运行的结果文件与一次阈值不达标的非零退出码演示。全部数据虚构。

## 一、验收标准逐条对照（实测）

| 验收标准 | 交付物 | 验证方式 |
|---|---|---|
| 1. 脚本覆盖 4 类请求并设置 P95 与错误率阈值 | perf/k6/members_list.js（list_default / filter_combo / search_company / search_contact / page_deep） | results/summary_run1.json：56675 请求全过 checks |
| 2. 阈值不达标时 k6 以非零退出码结束 | thresholds 带 abortOnFail: true | Run 2 实测：延迟桩（1200ms）→ P95 1239.8ms 越限 → **进程退出码 99**，日志含 "thresholds ... were crossed; ... abortOnFail"（results/k6_threshold_fail_stdout.txt） |
| 3. 附一次在测试环境运行的结果文件 | results/summary_run1.json + k6_run1_stdout.txt + run_report.md | Run 1 实测：P95 42.6ms < 1000ms、错误率 0 < 0.005，退出码 0；数字全部由 --summary-export 自动提取（scripts/make_report.py） |

## 二、负载剖面

- 全量（脚本默认）：50 VU 持续 10 分钟 → 分 5 步加压到 150 VU（30/60/90/120/150，每步 2m）→ 150 VU 持续 5 分钟。总时长约 25 分钟。
- 冒烟（`K6_QUICK=1`）：Run 1 证据即此剖面（约 2.5 分钟）；场景结构、四类请求轮换与阈值判定逻辑与全量一致，仅时长缩放。README 声明，便于无长时间测试环境时的验证。
- 阈值：`http_req_duration p(95)<1000`、`http_req_failed rate<0.005`，均 abortOnFail。

## 三、环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| K6_TARGET_URL | 是 | 被测地址；缺失时脚本 fail fast 抛错 |
| K6_API_TOKEN | 否 | Bearer 令牌（桩服务不校验） |
| K6_TEST_KEYWORDS | 否 | 逗号分隔自定义搜索关键词 |
| K6_QUICK | 否 | =1 时使用冒烟剖面 |

## 四、复现

```bash
# 1) 起桩（测试环境）
python scripts/stub_server.py          # 127.0.0.1:8077
# 2) 冒烟剖面实测
K6_TARGET_URL=http://127.0.0.1:8077 K6_QUICK=1 k6 run perf/k6/members_list.js --summary-export results/summary_run1.json
# 3) 阈值不达标演示
STUB_PORT=8078 STUB_DELAY_MS=1200 python scripts/stub_server.py
K6_TARGET_URL=http://127.0.0.1:8078 K6_QUICK=1 k6 run perf/k6/members_list.js --vus 5 --duration 20s   # 退出码 99
# 4) 重新生成报告（自动提取，无手写数字）
python scripts/make_report.py
```

边界行为（桩实现 + README 记录）：空关键词/超长关键词 → 400；第 20 页有数据（500 条种子）；`search_in=company|contact` 分字段检索。

## 五、对接点

- 真实接口路径/响应结构以桩为准（`{list, total, page, page_size}`）；S2-CRM 合入后仅改 K6_TARGET_URL 与按需调整 checks 字段名。
- k6 版本：v2.4.0（go1.26.11）。
