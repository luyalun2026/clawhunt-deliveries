# 工单 #2737 · S4-E2E-002 虚构测试数据工厂：会员企业、联系人、员工与房源

Python 数据工厂（Faker zh_CN，seed 可配置、默认固定）。build_* 只生成字典，create_* 调用接口落库（client 注入，桩或真实接口）。全部记录带 run_id 标签，数据全部虚构。

## 一、验收标准逐条对照（pytest 实跑，13 passed）

| 验收标准 | 实现 | 验证方式 |
|---|---|---|
| 1. 同一 seed 连续两次生成 100 家企业，输出 JSON diff 为空 | Faker.seed_instance + random.Random(seed) + 受控 uuid（getrandbits）三重固定 | TestAC1Reproducible：sample_enterprises(100) 两次 json.dumps(sort_keys) 相等；E2E_FACTORY_SEED 环境变量覆盖生效 |
| 2. 统一社会信用代码 100% 通过校验位 | GB 32100-2017 算法（30 字符集去 I/O/S/V/Z，加权因子 mod 31） | TestAC2Uscc：100 条样本全过 + 5 类负样本（改校验位/改主体/长度/排除字符）全拒 |
| 3. 企业名以「（虚构）」结尾、联系人姓名以「测试」开头 | 字段生成器模板固定 | TestAC3Naming：100 家企业 + 全部联系人逐条断言 |
| 4. 7 类员工各 1 个账号并成功登录测试环境 | build_staff_team 按 STAFF_ROLES 七岗位；create_staff_and_login 走桩登录 | TestAC4StaffLogin：7 类各 1 个、token 三段式可验签（pytest 输出见 outputs/run-report.md） |

## 二、对象与字段

- **会员企业**：名称「示例×科技/贸易/制造/物流/咨询/文化有限公司（虚构）」、uscc（校验位通过）、产业方向取自 10 项标签字典、lifecycle_status。
- **联系人**：姓名「测试×NN」、手机号由虚构号段生成器产生（190/192 前缀，不与现网号段重叠）、职务、是否决策人。
- **员工账号**：招商顾问 / 运营主管 / 会所负责人 / 会员经理 / 前台 / 财务 / 管理员 7 类。
- **楼层与房源**：独立办公室（含工位数）、开放工位区（含工位数）、共享空间（count_rentable=False 不计出租率、工位数为 0）。
- **价格规则**：会籍档位 × 空间类型 × 租期 × 付款方式，amount_cents 整数分（负值/小数拒绝）。

## 三、批量与覆盖

- `build_companies(count=100)` 批量；`build_company({...overrides})` 单字段覆盖（覆盖后仍过校验，测试断言）。
- `count=0` 返回空列表。
- run_id：`run-<seed>`，每条记录必带（测试断言）。

## 四、create_* 与对接点

- create_* 接受 client 参数（duck-typing：`client.post(path, json=...)`）；测试用 `tests/stub_client.py`（本地 HMAC-JWT 登录桩），真实环境替换为 `requests.Session` 即可，接口路径 `/api/crm/companies`、`/api/iam/staff` 以 README 常量为准。
- S2-CRM / S2-IAM / S2-SPACE 未合入时全部桩先行。

## 五、样例输出与复现

- `outputs/enterprises_100.json`：seed=20261129 的 100 家企业（含联系人/房源/价格规则），run_id=run-20261129。

```bash
git clone --branch 2737 https://github.com/luyalun2026/clawhunt-deliveries.git
cd clawhunt-deliveries
python -m pytest tests -q            # 见 outputs/run-report.md 实测汇总（13 passed）
python verify.py                     # 重新生成 outputs/
```

依赖：faker、pytest。`outputs/verify.json` 由 pytest junit 自动提取（13 passed / 0 failed / all_groups_passed=true），无手写数字。
