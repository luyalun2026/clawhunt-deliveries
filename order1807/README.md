# 订单 1807 · 求职者端 H5（任务 2/5）

可运行交付：React + TypeScript H5 求职者端 + FastAPI mock 服务，按共用接口契约 v1 实现。全部数据为合成数据，无真实个人信息，不向外部模型发送任何示例数据。

## 在线浏览仓库

源码与全部证据已公开托管：**https://github.com/luyalun2026/clawhunt-deliveries/tree/main/order1807**

- 在该目录页可直接浏览/下载任意文件（含 28 张截图与断网录屏）
- 提交：`909cd430f1b33ddf637c4e14bac3584a8b0d02d0`
- 说明：若所在网络无法访问 `raw.githubusercontent.com`，请使用上面的 GitHub 网页目录链接，不要用 raw 直链。

## 一键启动（干净机器）

```bash
docker compose up --build
```

- H5：http://127.0.0.1:5173/?source_channel=wechat-group
- Mock API / OpenAPI：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/healthz

停止：`docker compose down`。

## 无 Docker 的本地验证

```bash
# 后端
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# 前端（另一个终端）
npm install
npm run dev
```

## 一条命令跑通 E2E

```bash
npx playwright test
```

日志见 `evidence/e2e-run.txt`（原生路径）与 `evidence/e2e-docker-compose.txt`（compose 路径）；原始 Playwright 报告见 `playwright-report/`。

### 本次交付的实测记录（2026-12-20 ~ 12-21）

- 契约测试：`pytest backend/tests/test_contract.py -q` → **12 passed / 0.85s**
- E2E（原生路径，FastAPI :8000 + Vite :5173）：**14 passed / 42.2s**
- **E2E（docker compose 路径，两容器）→ 14 passed / 38.9s**，`evidence/e2e-docker-compose.txt`
- 视觉证据：`evidence/screenshots/` **28 张**（375 / 390 / 414 / 150% 字体 × 7 屏），四组配置均无横向溢出
- 断网证据：`evidence/video/offline-recovery.webm`（500 KB，断网 10 秒后恢复，进度与同意状态保留）
- 结果码：`R1234`；页面错误数：0
- Compose 启动日志：`evidence/docker-compose-up.txt`；backend 容器健康检查 `healthy`

验证环境说明：两条路径均已实测。Docker 路径使用 Docker Desktop 4.103.0（Docker VMM 后端）+ Engine 29.10.2，`docker compose up --build -d` 构建并启动成功，两容器 healthy/running，Playwright 直接打到容器栈（5173 前端容器 → 8000 后端容器）全绿。国内网络下拉镜像若失败，可在 `~/.docker/daemon.json` 配置 `registry-mirrors`（本次实测用 daocloud / 1ms.run / xuanyuan.me），镜像地址本身保持官方不变。Playwright 首次运行会自动下载匹配浏览器；本机使用已缓存的 Chromium 1254，通过 `PW_CHROMIUM_PATH` 指定。

**容器网络代理说明**：`vite.config.ts` 的代理目标由环境变量 `API_TARGET` 决定，默认 `http://127.0.0.1:8000`（本地原生路径）；`docker-compose.yml` 中为 frontend 容器注入 `API_TARGET=http://backend:8000`，使容器能经 Docker 内网解析到后端容器。若改用容器名以外的方式编排，只需覆盖该环境变量。

无 Docker 且 Python 解释器不在 PATH 时：

```bash
PW_BACKEND_CMD="/abs/path/to/.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000" npx playwright test
```

## 验收标准对照

| AC | 实现位置 | 证据 |
|---|---|---|
| 1 可运行成果优先 | 本仓库 + 本 README + compose | 源码仓库本体 |
| 2 一条命令走完 7 步主流程 | `src/App.tsx` | `tests/flow.spec.ts` 主流程用例 |
| 3 同意拦截 / 出口 / 版本与时间 | `src/App.tsx` consent 步骤 | `AC3-1/2/3` 用例 |
| 4 AI 身份标识每屏可见 | `src/App.tsx` 全局 badge | `AC4` 用例 + 截图 |
| 5 个人信息自助四项 + 撤回双清 | `src/App.tsx` me 步骤 | `AC5-1/2` 用例 |
| 6 三宽度 + 150% 字体不错位 | `src/styles.css` rem 布局 | `tests/visual.spec.ts` 28 张截图 |
| 7 断网 10 秒恢复不丢进度 | localStorage 逐步落盘 | `evidence/video/offline-recovery.webm` |
| 8 E2E 一条命令全绿 | `tests/flow.spec.ts` | `evidence/e2e-run.txt` |

## 接口契约对接点（共用接口契约 v1）

| 路径 | 用途 | 消费方 |
|---|---|---|
| `POST /api/v1/sessions` | 建会话，带 `source_channel` | 任务 1 |
| `GET /api/v1/consent/version` | 取同意版本与文本 | 任务 5 |
| `POST /api/v1/consent` | 上送 `accepted/version/agreed_at` | 任务 5 |
| `GET /api/v1/policies?q=` | 政策问答，带 `citations` | 任务 3 |
| `GET /api/v1/stations?city=` | 站点推荐，含距离/在招/时段 | 任务 3 |
| `POST /api/v1/candidate/profile` | 7 项报名，返回脱敏令牌 | 任务 1 |
| `POST /api/v1/bookings` | 预约，返回 `result_code` | 任务 3 |
| `GET/PUT/DELETE /api/v1/me/profile` | 查看/更正/导出/删除 | 任务 5 |
| `POST /api/v1/me/withdraw` | 撤回授权 | 任务 5 |

`openapi.json` 为 FastAPI 生成的规范文件，契约测试位于 `backend/tests/test_contract.py`：

```bash
.venv/Scripts/python -m pytest backend/tests/test_contract.py -q
```

替换为真实服务时，只需让 Vite proxy `/api` 指向真实后端，H5 代码无需改动。

## 数据合规

- 所有姓名、手机号、站点、政策文本均为合成示例。
- 姓名与手机号在提交后仅返回不可逆令牌（`name_token` / `phone_token`），明文不写入前端持久化存储。
- 撤回授权同时清空服务端会话状态与浏览器 localStorage / sessionStorage。
- 未集成任何境外模型调用。

## 依赖许可

React（MIT）、React DOM（MIT）、Vite（MIT）、TypeScript（Apache-2.0）、Playwright（Apache-2.0）、FastAPI（MIT）、uvicorn（BSD）、pydantic（MIT）、httpx（BSD）、pytest（MIT）。不含 GPL / AGPL 依赖。

## 范围外

小程序容器与上架、实名核验、Agent 引擎与业务后端、存量系统改造与数据迁移，由其他任务或发单方负责。
