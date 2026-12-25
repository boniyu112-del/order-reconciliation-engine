# Order Reconciliation Engine V1.0 开发任务清单

SDD 第四阶段。仅拆解任务，尚未启动开发。依据 [PRD](PRD.md) §6、§9、[SPEC](SPEC.md) §1–8、[PLAN](PLAN.md) §8–12。以下文件范围仅在后续明确授权相应任务时适用。

## 1. 执行与状态管理

| 状态 | 使用条件 |
|---|---|
| PENDING | 待执行，未获授权或尚未启动 |
| IN_PROGRESS | 已获本次任务或批次授权，所有直接前置均已 COMPLETED，开始执行 |
| BLOCKED | 发现规格冲突、缺少前提或需要范围外修改。记录阻塞及影响，暂停受影响任务 |
| FAILED | 已执行验收但未通过，保留失败证据 |
| COMPLETED | 实际执行完成，所有本任务关卡通过且证据齐全 |

仅执行明确授权的任务或批次。前置未通过不得启动下游。BLOCKED、FAILED 解除原因后，在有效授权内重新进入 IN_PROGRESS 并重验。上游变更使旧证据失效时，暂停相关下游并重新验收。不得删除测试、跳过失败、降低阈值、伪造结果或凭静态检查宣布开发完成。

每次在会话交付记录中按任务保留编号、授权范围、开始与结束时间、前置证据、环境版本、实际文件差异、命令、预期与实际、退出码、耗时、脱敏失败原因、重试历史和状态。仅在单独授权后回写任务状态或保存额外文件。只读任务发现失败应回到相应上游修复，不能自行扩大写入范围。

全部任务使用项目 .venv、标准库与本地合成数据。禁止访问凭证、真实客户数据、付费 API、追踪服务、外部网络、安装依赖、修改全局配置、其他项目或 Git 提交推送。不得修改 AGENTS.md、冻结文档、原单笔函数或原回归文件。每张任务卡的允许文件为最大写入范围，其他文件只读。所有开发采用 UTF-8、四空格、PEP 8 和公共类型标注，模块导入无副作用。

## 2. 调度与并行约束

P1 至 P6 逐包串行，工作包全部任务通过才进入下一包。卡片列直接依赖，传递依赖同样生效。

- TASK-001 至 TASK-012 依编号串行。先锁定单笔兼容，再依次建立预检、索引、隔离、匹配、汇总和结果契约。共享源文件或测试文件的写入不得并行。
- TASK-012 完成后，TASK-013 与 TASK-014 可并行，分别独占 tests/test_orders.py 和 tests/benchmark_orders.py，容量测试只加载自己的测试模块，性能工具试跑不作为成绩。
- 两者均通过后，TASK-015 与 TASK-016 可在独立只读进程中并行，使用进程内隔离，不改变共享配置。资源不足时串行。
- 两项复核均通过后，TASK-017 独占环境，随后 TASK-018 串行核验证据。不得同时执行其他任务。调度以卡片依赖为准。

## 3. 冻结规则与离线关卡

- Q01–Q04、D01–D03。列表容器，必需键 order_id、amount、status。ID 为非空字符串、首尾无空白、区分大小写、保留前导零。金额为非负整数，拒绝 bool、浮点和字符串。状态仅「已付款」「待付款」。非字典仅一错；字典全部错逐键报告，缺键与非法值不重复报。无合法 ID 位置 U 按来源与零基索引去重。合法 ID 即使其他字段非法也参与重复检测。
- Q05–Q06、D04–D05。重复按来源和 ID 计，F 为有合法 ID 的非法记录 ID 集合，R 为重复 ID 并集，H=F∪R。隔离两侧全部相关记录。无 ID 不猜测配对。仅双侧有效记录比较，单侧仅缺失。
- Q07–Q09、D06、D08。有效并集按 ID 一次计入，两种状态均计，缺侧仅数学补零。异常订单按合法 ID 去重，分类按问题计。非法或隔离使 complete=false；仅比较差异、缺失或双空仍完整。全隔离不等于双空。
- Q10–Q11、D07。无问题 PASS，有业务问题 ISSUES。ERROR 保留固定错误码与脱敏原因，complete=false，summary 与 scope 为 null，issues 为空。JSON 字段、类型、排序严格按 SPEC §5–6。Q12 见第 4 节。
- 后续命令均在根目录离线执行。R 为 `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_reconciliation.py -v`。U 为 `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v`，仅运行截至该任务已建立的测试，另记录本任务对应子用例。TASK-013 并行时用 `-p test_orders.py` 限定发现范围。B 为 `.\.venv\Scripts\python.exe -B -m tests.benchmark_orders`。运行前确认加载项目模块。
- 有实现改动的任务先在允许范围内补独立预期，再实现并复跑。中间阶段验证私有单元，公开入口集成后复测。不得提前导入尚不存在的接口。每项有测试命令的关卡均要求退出码 0、相关断言全部通过、无跳过。故障测试须验证预期错误返回。

## 4. 容量与计时口径

按 SPEC §7，任一侧原始条数大于 10000 即 ERROR。性能组每侧恰好 10000 条，i 为 0 至 9999，A 为 K 加十进制 i，金额 1 已付款。三组均应完整。

| B 侧 | 状态 | 纳入数 | 问题数 | 净差异 | 绝对差异 |
|---|---|---:|---:|---:|---:|
| 同 A | PASS | 10000 | 0 | 0 | 0 |
| 仅将前缀改为 L | ISSUES | 20000 | 20000 | 0 | 20000 |
| 同 ID、金额 2 待付款 | ISSUES | 10000 | 20000 | −10000 | 10000 |

本地 Windows 断网，每组预热一次、正式五次。用 time.perf_counter 从调用前到完整字典返回，含校验及排序，不含造数、外部序列化和断言。逐次记录耗时与 CPU、内存、系统及 Python 版本。每组最大值 ≤ 5 秒，不引入运行时超时规则。

## 5. 追踪矩阵

每行保留冻结关系。任务卡按本表各行展开需求并集。多任务共同覆盖同一用例时，各自仅验证卡片范围，最终按 PLAN §10 和 SPEC §8 补充断言核销。

| 验收 | 技术测试 | 需求 | 决策 | 任务 |
|---|---|---|---|---|
| AC-001 | T-001 | REQ-001、REQ-007、REQ-008、REQ-009 | Q01 Q10 | TASK-008、TASK-009、TASK-011、TASK-016、TASK-018 |
| AC-002 | T-002 | REQ-002、REQ-009 | Q02 Q03 Q04 Q06 D02 | TASK-004、TASK-009、TASK-016、TASK-018 |
| AC-003 | T-003 | REQ-003 | Q05 D04 | TASK-005、TASK-006、TASK-009、TASK-016、TASK-018 |
| AC-004 | T-004 | REQ-004 | Q08 D05 D06 | TASK-007、TASK-008、TASK-009、TASK-016、TASK-018 |
| AC-005 | T-005 | REQ-005、REQ-007、REQ-008 | Q07 Q09 | TASK-007、TASK-008、TASK-009、TASK-016、TASK-018 |
| AC-006 | T-006 | REQ-006 | Q04 D05 | TASK-007、TASK-009、TASK-016、TASK-018 |
| AC-007 | T-007 | REQ-007 | Q07 | TASK-008、TASK-009、TASK-016、TASK-018 |
| AC-008 | T-008 | REQ-005、REQ-006、REQ-008 | Q09 D06 | TASK-007、TASK-008、TASK-009、TASK-012、TASK-016、TASK-018 |
| AC-009 | T-009 | REQ-002、REQ-003、REQ-004、REQ-007、REQ-008 | Q05 Q06 Q08 D03 D05 | TASK-006、TASK-007、TASK-008、TASK-009、TASK-011、TASK-016、TASK-018 |
| AC-010 | T-010 | REQ-009、REQ-010 | Q10 D07 | TASK-009、TASK-010、TASK-011、TASK-016、TASK-018 |
| AC-011 | T-011 | REQ-010、REQ-001 | Q01 Q11 | TASK-009、TASK-011、TASK-012、TASK-015、TASK-016、TASK-018 |
| AC-012 | T-012 | REQ-011 | 兼容 | TASK-001、TASK-002、TASK-016、TASK-018 |
| AC-013 | T-013 | REQ-012 | 离线 | TASK-002、TASK-012、TASK-015、TASK-016、TASK-018 |
| AC-014 | T-014 | REQ-001、REQ-009、REQ-012 | Q01 Q12 D06 | TASK-003、TASK-013、TASK-014、TASK-016、TASK-017、TASK-018 |
| AC-015 | T-015 | REQ-002、REQ-008、REQ-009 | D01 D02 Q06 | TASK-004、TASK-009、TASK-012、TASK-016、TASK-018 |
| AC-016 | T-016 | REQ-002、REQ-003、REQ-007、REQ-008 | D03 D04 D08 | TASK-005、TASK-006、TASK-008、TASK-009、TASK-016、TASK-018 |
| AC-017 | T-017 | REQ-001、REQ-002、REQ-007 | Q02 Q03 Q04 D02 | TASK-004、TASK-006、TASK-009、TASK-016、TASK-018 |

## 6. 任务卡

### TASK-001 记录单笔兼容基线

- 所属工作包：P1
- 开发目标：在任何开发改动前取得可复核基准
- 前置依赖：无
- 允许文件：无（只读）
- 实施内容：核对导入路径、参数和源码摘要，运行原套件并保存逐例结果
- 禁止操作及边界：不得改动实现或原测试，不跳过失败项
- 对应 REQ：REQ-011
- 对应 AC：AC-012
- 对应 T：T-012
- 测试及验收方法：运行 R，核对 3 个原测试方法及其子用例
- 完成条件：原套件退出码 0、无跳过且输出已留存
- 任务状态：COMPLETED
- 开始时间：2026-12-22T20:33:41.3412214+08:00
- 完成时间：2026-12-22T20:34:57.3460187+08:00
- 本次授权 P1，前置无。Windows PowerShell，项目 .venv Python 3.13.14，根目录执行。只读检查，仅更新本卡记录。源码 SHA-256 为 1e965405bdce4a154af0e926212a346027c40d5d8b1c4b7f9dd3daa12cde4867。
- 原套件 3 个方法通过，6 个金额、10 个类型、2 个负数子用例，无跳过。补充只读探针 6 个正常、18 个异常输入均符合 SPEC §1。expected 优先。无失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_reconciliation.py -v
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.001s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import inspect
assert __debug__
from src.reconciliation import reconcile_amount as f
print(f.__module__, f.__name__, inspect.signature(f))
assert f.__module__=='src.reconciliation' and str(inspect.signature(f))=='(expected: int, actual: int) -> dict'
for a,b,d in [(75,75,0),(90,60,30),(60,90,-30),(0,0,0),(0,10,-10),(10,0,10)]:
 r=f(expected=a,actual=b)
 assert type(r) is dict and r==dict(expected=a,actual=b,difference=d,matched=d==0)
 assert all(type(v) is (bool if k=='matched' else int) for k,v in r.items())
 print(r)
for x in [-1,'42',42.0,None,True,False]:
 for a,b,name in [(x,0,'expected'),(0,x,'actual'),(x,False,'expected')]:
  try: f(a,b)
  except (TypeError,ValueError) as e:
   assert type(e) is (ValueError if x==-1 else TypeError)
   assert str(e)==name+(' must be non-negative' if x==-1 else ' must be an integer')
   print(repr((a,b)),type(e).__name__,e)
  else: raise AssertionError"
src.reconciliation reconcile_amount (expected: int, actual: int) -> dict
{'expected': 75, 'actual': 75, 'difference': 0, 'matched': True}
{'expected': 90, 'actual': 60, 'difference': 30, 'matched': False}
{'expected': 60, 'actual': 90, 'difference': -30, 'matched': False}
{'expected': 0, 'actual': 0, 'difference': 0, 'matched': True}
{'expected': 0, 'actual': 10, 'difference': -10, 'matched': False}
{'expected': 10, 'actual': 0, 'difference': 10, 'matched': False}
(-1, 0) ValueError expected must be non-negative
(0, -1) ValueError actual must be non-negative
(-1, False) ValueError expected must be non-negative
('42', 0) TypeError expected must be an integer
(0, '42') TypeError actual must be an integer
('42', False) TypeError expected must be an integer
(42.0, 0) TypeError expected must be an integer
(0, 42.0) TypeError actual must be an integer
(42.0, False) TypeError expected must be an integer
(None, 0) TypeError expected must be an integer
(0, None) TypeError actual must be an integer
(None, False) TypeError expected must be an integer
(True, 0) TypeError expected must be an integer
(0, True) TypeError actual must be an integer
(True, False) TypeError expected must be an integer
(False, 0) TypeError expected must be an integer
(0, False) TypeError actual must be an integer
(False, False) TypeError expected must be an integer
```

### TASK-002 补充兼容断言与合成夹具

- 所属工作包：P1
- 开发目标：锁定旧接口的返回和错误行为
- 前置依赖：TASK-001
- 允许文件：新建 tests/test_orders.py
- 实施内容：新增 unittest 用例与合成订单构造器，检查关键字调用、双参数非法时的顺序及错误消息
- 禁止操作及边界：不导入尚未实现的批量入口，不改原套件
- 对应 REQ：REQ-011、REQ-012
- 对应 AC：AC-012、AC-013
- 对应 T：T-012、T-013
- 测试及验收方法：运行 U，核对 expected=60、actual=90 的四字段及类型，覆盖 0、负数、非整数、布尔值
- 完成条件：差额 −30、matched 为 False，按参数顺序抛出 SPEC §1 指定异常，夹具互不共享可变对象
- 任务状态：COMPLETED
- 开始时间：2026-12-22T20:35:08.5003771+08:00
- 完成时间：2026-12-22T20:35:50.8448690+08:00
- 本次授权 P1，前置 TASK-001 已完成，见上卡基线。Windows PowerShell，项目 .venv Python 3.13.14，根目录执行。新增 tests/test_orders.py，另更新本卡记录。
- 全量 9 个方法通过（原有 3、新增兼容 4、夹具 2），无失败、跳过或重试。60 与 90 的关键字调用差额 −30、matched 为 False。精确类型、异常消息、先校验 expected 及四个列表与八个记录对象的独立性均符合预期。仅验证 P1，不代表批量对账或完整 T-013 已通过。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.002s

OK
```

### TASK-003 实现容器和容量预检

- 所属工作包：P2
- 开发目标：确定首个整体输入错误
- 前置依赖：TASK-002
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：新增私有预检，先 A 后 B 检查 list，再依次检查原始长度，允许 0 至 10000 条
- 禁止操作及边界：不预先过滤记录，不扫描超限列表内容
- 对应 REQ：REQ-001、REQ-009、REQ-012
- 对应 AC：AC-014
- 对应 T：T-014
- 测试及验收方法：运行 U 的预检子用例，分别传元组、空列表、10000 和 10001 条及双错误
- 完成条件：A 超限且 B 非列表优先 INVALID_INPUT_B，双超限优先 LIMIT_EXCEEDED_A，单侧码符合 SPEC §5.2
- 任务状态：COMPLETED
- 开始时间：2026-12-22T20:38:58.3285092+08:00
- 完成时间：2026-12-22T20:39:37.8816818+08:00
- 授权 P2，TASK-002 已完成。Windows PowerShell，项目 .venv Python 3.13.14。修改 tests/test_orders.py 与 src/reconciliation.py，新增私有预检与 4 个方法（21 个 subTest）。空列表和上限可接受，四种错误、优先级及禁止扫描断言均符合 SPEC §5.2。基线 9/9，改动后 13/13，无跳过、失败或重试。未验证公开入口。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.003s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 13 tests in 0.003s

OK
```

### TASK-004 实现字段校验与单侧索引

- 所属工作包：P2
- 开发目标：保留原位置及全部字段问题
- 前置依赖：TASK-003
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：按来源和零基索引扫描，非字典仅报 NOT_DICT。逐键区分缺失与非法，合法 ID 先入索引。收集 U、F 和合法字段投影
- 禁止操作及边界：不改写输入，不转换 ID、金额或状态，不回显非法值
- 对应 REQ：REQ-001、REQ-002、REQ-007、REQ-008、REQ-009
- 对应 AC：AC-002、AC-015、AC-017
- 对应 T：T-002、T-015、T-017
- 测试及验收方法：运行 U，逐项使用 SPEC §8 T-017 边界；用 None、空字典和同条三错检查位置及计数
- 完成条件：None 仅一个问题，空字典三个缺键，三错记录无合法 ID 只计一次，其他字段非法仍登记合法 ID
- 任务状态：COMPLETED
- 开始时间：2026-12-22T20:39:44.2182897+08:00
- 完成时间：2026-12-22T20:40:57.6963592+08:00
- 授权 P2，TASK-003 已完成。Windows PowerShell，项目 .venv Python 3.13.14。修改 src/reconciliation.py、tests/test_orders.py，新增单侧扫描、字段问题构造与 6 个测试方法。原 reconcile_amount 函数文本一致。
- 全量 19/19，旧 9 个方法均通过。运行期统计本卡 24 个 subTest，预检 21 个。非字典一错，空字典三个缺键，三错无合法 ID 只计一个位置。合法 ID 保留全部原索引，输入未改写。无失败、跳过或重试。未实施重复检测、双侧隔离或公开批量接口。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 19 tests in 0.007s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import unittest, collections
counts=collections.Counter()
class Results(unittest.TestResult):
 def addSubTest(self,test,subtest,err):
  super().addSubTest(test,subtest,err)
  if err is None: counts[type(test).__name__]+=1
r=Results()
unittest.defaultTestLoader.discover('tests').run(r)
print(r,counts)
assert r.wasSuccessful() and not r.skipped and r.testsRun==19"
<__main__.Results run=19 errors=0 failures=0> Counter({'SourceScanTests': 24, 'AmountCompatibilityTests': 21, 'PrecheckTests': 21, 'ReconciliationTests': 18})
```

### TASK-005 检测来源内重复 ID

- 所属工作包：P3
- 开发目标：按来源与合法 ID 分组报告重复
- 前置依赖：TASK-004
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：检查两侧索引列表，长度大于 1 时各生成一个 DUPLICATE_ID，保留全部升序索引并求 R
- 禁止操作及边界：不得合并跨侧问题，不得排除其他字段非法的同 ID 行
- 对应 REQ：REQ-002、REQ-003、REQ-007、REQ-008
- 对应 AC：AC-003、AC-016
- 对应 T：T-003、T-016
- 测试及验收方法：运行 U，交换重复侧，再输入 T-016 双侧重复样本
- 完成条件：单侧重复仅一组；双侧分别为 A[0,1,2]、B[0,1]，保留 A[1] 金额问题
- 任务状态：COMPLETED
- 本次补录确认时间：2026-12-23T12:09:19.8038370+08:00
- 本次授权补录，前置 TASK-004 已完成。按上次交付核对 _find_duplicates 和 DuplicateTests（4 个方法）。原 P3 在本任务后全量 23 个通过。本次重跑 30 个全部通过，含双侧 K1 两个重复问题，索引 A[0,1,2]、B[0,1]，保留 A[1] 非法金额。未重写实现或追填历史时间。
- 与 P3 交付 SHA-256 一致，src/reconciliation.py 为 f4bd9af267ff65afe1cfe000cd3e11c3456bf69edf34215f2fe99370322825f9，tests/test_orders.py 为 2465f8cbda5951a71ae359946adc1cb0c910c7dae790aaa90b12da2e59bea77e。本次 Windows PowerShell，项目 .venv Python 3.13.14，TASK-005、006 共用以下复核记录，无失败、跳过或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 30 tests in 0.006s

OK
```

### TASK-006 构建隔离集合及有效映射

- 所属工作包：P3
- 开发目标：在匹配前完成双侧排除
- 前置依赖：TASK-005
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：求 H=F∪R，排除 U 和两侧所有 H 记录，按位置去重，建立每侧唯一有效记录字典
- 禁止操作及边界：不猜测无效 ID，不择一、不合并，不为连带隔离另报问题
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-007、REQ-008
- 对应 AC：AC-003、AC-009、AC-016、AC-017
- 对应 T：T-003、T-009、T-016、T-017
- 测试及验收方法：运行 U，对 T-009 三例比对剩余键；对 T-016 校验排除数；对 T-017 无效 ID 检查对侧保留
- 完成条件：T-016 排除 A 三条、B 两条，H 仅 K1；无效 ID 不会隔离另一侧合法订单
- 任务状态：COMPLETED
- 本次补录确认时间：2026-12-23T12:09:37.8220724+08:00
- 本次授权补录，前置 TASK-005 已确认。核对 P3 交付实现 _isolate 及 IsolationTests（7 个方法）。T-009 剩余键正确，T-016 仅隔离 K1，A 排除 3 条、B 排除 2 条，T-017 未猜测无效 ID。输入与扫描数据独立性通过。
- 本次共用 TASK-005 所列源码及测试哈希、环境、命令和终端记录。全量 30/30，0.006s，退出码 0，无失败、跳过或重试。本次仅补录确认，不追填历史时间。

### TASK-007 匹配订单并生成差异证据

- 所属工作包：P4
- 开发目标：按唯一 ID 比较剩余记录
- 前置依赖：TASK-006
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：遍历两侧字典键并集，缺失仅报 MISSING_ORDER；双侧存在分别比较金额和状态，保留实际侧索引与值
- 禁止操作及边界：禁止双重扫描，禁止缺失补零触发比较问题
- 对应 REQ：REQ-002、REQ-003、REQ-004、REQ-005、REQ-006、REQ-007、REQ-008
- 对应 AC：AC-004、AC-005、AC-006、AC-008、AC-009
- 对应 T：T-004、T-005、T-006、T-008、T-009
- 测试及验收方法：运行 U，覆盖单侧零金额、交换来源、同时金额与状态不同、隔离后缺失检查
- 完成条件：缺失侧标识正确，零金额也只报缺失，双差异保留两项，H 内无缺失
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:09:42.8852421+08:00
- 完成时间：2026-12-23T12:10:29.2578025+08:00
- P4 授权，前置 TASK-006 已复核完成。项目根目录 Windows PowerShell，.venv Python 3.13.14。修改 tests/test_orders.py 和 src/reconciliation.py，新增 _match_orders、_evidence 及 5 个测试方法。双向缺失及零金额仅报缺失，隔离无额外问题，双差异分别保留原索引及证据且不修改输入。全量 35/35，无跳过、失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 35 tests in 0.010s

OK
```

### TASK-008 汇总金额、问题及完整性

- 所属工作包：P4
- 开发目标：让每个纳入 ID 只累计一次
- 前置依赖：TASK-007
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：按 SPEC §4 计算两侧总额、Σ(A−B)、Σabs(A−B)，仅数学计算缺侧补零。汇总问题、去重合法 ID、U、scope 和 complete
- 禁止操作及边界：不用浮点数，不遗漏待付款，不把隔离金额计入
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-005、REQ-006、REQ-007、REQ-008、REQ-009
- 对应 AC：AC-001、AC-004、AC-005、AC-007、AC-008、AC-009、AC-016
- 对应 T：T-001、T-004、T-005、T-007、T-008、T-009、T-016
- 测试及验收方法：运行 U，手算抵消、单侧、混合和全隔离样本，检查九类计数之和与明细长度
- 完成条件：T-007 净 0 绝对 20；T-008 两问题一个订单；T-016 零纳入、零金额、不完整且保留三项问题
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:10:40.2805200+08:00
- 完成时间：2026-12-23T12:12:04.8523709+08:00
- P4 授权，前置 TASK-007 已完成。项目根目录 Windows PowerShell，.venv Python 3.13.14。修改 tests/test_orders.py 和 src/reconciliation.py，新增 _Statistics、_summarize 与 8 个测试方法。T-007 净 0 绝对 20；T-008 两项问题仅一个异常订单；T-016 纳入 0、金额为 0、三项问题且不完整。混合样本九类计数、范围、两项金额不变量及输入独立性通过。
- 全量 43/43（原 30、新 13），新增 8 个 subTest，总计 105 个。无失败、跳过或重试。只验证内部处理结果，不包含公开接口、最终 JSON 或性能验收。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 43 tests in 0.014s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import unittest, collections
counts=collections.Counter()
class Results(unittest.TestResult):
 def addSubTest(self,test,subtest,err):
  super().addSubTest(test,subtest,err)
  if err is None: counts[type(test).__name__]+=1
r=Results()
unittest.defaultTestLoader.discover('tests').run(r)
print(r,counts)
assert r.wasSuccessful() and not r.skipped and r.testsRun==43"
<__main__.Results run=43 errors=0 failures=0> Counter({'SourceScanTests': 24, 'AmountCompatibilityTests': 21, 'PrecheckTests': 21, 'ReconciliationTests': 18, 'IsolationTests': 9, 'DuplicateTests': 4, 'MatchingTests': 4, 'SummaryTests': 4})
```

### TASK-009 集成批量入口与结果构造

- 所属工作包：P5
- 开发目标：返回稳定的三态字典
- 前置依赖：TASK-008
- 允许文件：修改 src/reconciliation.py、tests/test_orders.py
- 实施内容：在 src.reconciliation 增加 reconcile_orders(orders_a: list[object], orders_b: list[object]) -> dict[str, object]，串联预检到汇总，固定七键、九类问题和五个错误码，按 SPEC §6 排序并独立构造失败结果
- 禁止操作及边界：不改变 reconcile_amount，不保留跨调用状态，不捕获进程退出或用户中断
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-005、REQ-006、REQ-007、REQ-008、REQ-009、REQ-010
- 对应 AC：AC-001、AC-002、AC-003、AC-004、AC-005、AC-006、AC-007、AC-008、AC-009、AC-010、AC-011、AC-015、AC-016、AC-017
- 对应 T：T-001、T-002、T-003、T-004、T-005、T-006、T-007、T-008、T-009、T-010、T-011、T-015、T-016、T-017
- 测试及验收方法：运行 U，公开接口覆盖双空、全隔离、非法容器及多错样本，核对输入快照。将 T-001 至 T-009、T-015 至 T-017 的预期落实为公开入口断言
- 完成条件：双空 PASS 且完整，全隔离 ISSUES 且不完整，整体错误 ERROR 且无业务结果，输入不变
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:15:48.6167283+08:00
- 完成时间：2026-12-23T12:17:06.2211015+08:00
- P5 授权，前置 TASK-008 已通过。Windows PowerShell，项目 .venv Python 3.13.14。修改 src/reconciliation.py、tests/test_orders.py。基线 43/43，新增 7 个公开接口测试后 50/50。三态、输入快照、预检优先级及 T-001 至 T-009、T-015 至 T-017 公开入口样本符合预期。 无跳过、失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 43 tests in 0.008s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_balanced_and_empty (test_orders.PublicTests.test_balanced_and_empty) ... ok
test_comparison_cases (test_orders.PublicTests.test_comparison_cases) ... ok
test_field_errors_and_strict_ids (test_orders.PublicTests.test_field_errors_and_strict_ids) ... ok
test_multiple_errors_and_full_isolation (test_orders.PublicTests.test_multiple_errors_and_full_isolation) ... ok
test_precheck_errors (test_orders.PublicTests.test_precheck_errors) ... ok
test_repeat_and_reverse (test_orders.PublicTests.test_repeat_and_reverse) ... ok
test_scope_and_exclusions (test_orders.PublicTests.test_scope_and_exclusions) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 50 tests in 0.026s

OK
```

### TASK-010 故障模拟与失败清理

- 所属工作包：P5
- 开发目标：验证部分结果不会泄露
- 前置依赖：TASK-009
- 允许文件：修改 tests/test_orders.py
- 实施内容：用 unittest.mock.patch 在已有差异后令汇总抛出带合成标记的 RuntimeError，撤销模拟后重试
- 禁止操作及边界：仅模拟本地故障，不触发真实服务，不放宽脱敏要求
- 对应 REQ：REQ-009、REQ-010
- 对应 AC：AC-010
- 对应 T：T-010
- 测试及验收方法：运行 U，对比 T-006 正常差异、T-010 故障及恢复调用
- 完成条件：故障与 SPEC §6.3 一致，错误码 EXECUTION_FAILED，无合成标记和残留，恢复后为 ISSUES
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:17:07.8893098+08:00
- 完成时间：2026-12-23T12:17:28.1877401+08:00
- P5 授权，前置 TASK-009 已通过。Windows PowerShell，项目 .venv Python 3.13.14。仅修改 tests/test_orders.py。全量 53/53。模拟汇总产生 STATUS_MISMATCH 后抛 RuntimeError，结果符合 §6.3，无合成标记和业务残留，恢复为原 ISSUES。中断与退出正常传播，预检错误未调用扫描。 无跳过、失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_exit_and_interrupt_propagate (test_orders.FailureTests.test_exit_and_interrupt_propagate) ... ok
test_failure_after_differences_then_recovery (test_orders.FailureTests.test_failure_after_differences_then_recovery) ... ok
test_precheck_stops_before_scan (test_orders.FailureTests.test_precheck_stops_before_scan) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_balanced_and_empty (test_orders.PublicTests.test_balanced_and_empty) ... ok
test_comparison_cases (test_orders.PublicTests.test_comparison_cases) ... ok
test_field_errors_and_strict_ids (test_orders.PublicTests.test_field_errors_and_strict_ids) ... ok
test_multiple_errors_and_full_isolation (test_orders.PublicTests.test_multiple_errors_and_full_isolation) ... ok
test_precheck_errors (test_orders.PublicTests.test_precheck_errors) ... ok
test_repeat_and_reverse (test_orders.PublicTests.test_repeat_and_reverse) ... ok
test_scope_and_exclusions (test_orders.PublicTests.test_scope_and_exclusions) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 53 tests in 0.052s

OK
```

### TASK-011 验证 JSON 输出契约

- 所属工作包：P5
- 开发目标：锁定字段、类型与版本
- 前置依赖：TASK-010
- 允许文件：修改 tests/test_orders.py
- 实施内容：独立构造 SPEC §6 三个期望对象，逐层检查精确键集、整数与布尔类型、null、证据和错误原因
- 禁止操作及边界：禁止从实际结果生成期望，禁止以宽松相等掩盖类型差异
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-007、REQ-008、REQ-009、REQ-010
- 对应 AC：AC-001、AC-009、AC-010、AC-011
- 对应 T：T-001、T-009、T-010、T-011
- 测试及验收方法：运行 U，按双空、T-009 第三例、模拟故障逐键比对并做 json 往返
- 完成条件：三例均符合版本 1.0 和完整契约，无附加键，九类计数在正常执行时全部存在
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:17:29.6303150+08:00
- 完成时间：2026-12-23T12:18:30.2113119+08:00
- P5 授权，前置 TASK-010 已通过。Windows PowerShell，项目 .venv Python 3.13.14。仅修改 tests/test_orders.py。全量 55/55。独立使用 SPEC §6.1–6.3 JSON 固定样例和 T-001、008 证据，递归核验键集、精确类型、数组顺序、空值及往返解析。 无跳过、失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_balanced_nonempty_and_comparison_evidence (test_orders.ContractTests.test_balanced_nonempty_and_comparison_evidence) ... ok
test_frozen_examples (test_orders.ContractTests.test_frozen_examples) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_exit_and_interrupt_propagate (test_orders.FailureTests.test_exit_and_interrupt_propagate) ... ok
test_failure_after_differences_then_recovery (test_orders.FailureTests.test_failure_after_differences_then_recovery) ... ok
test_precheck_stops_before_scan (test_orders.FailureTests.test_precheck_stops_before_scan) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_balanced_and_empty (test_orders.PublicTests.test_balanced_and_empty) ... ok
test_comparison_cases (test_orders.PublicTests.test_comparison_cases) ... ok
test_field_errors_and_strict_ids (test_orders.PublicTests.test_field_errors_and_strict_ids) ... ok
test_multiple_errors_and_full_isolation (test_orders.PublicTests.test_multiple_errors_and_full_isolation) ... ok
test_precheck_errors (test_orders.PublicTests.test_precheck_errors) ... ok
test_repeat_and_reverse (test_orders.PublicTests.test_repeat_and_reverse) ... ok
test_scope_and_exclusions (test_orders.PublicTests.test_scope_and_exclusions) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 55 tests in 0.113s

OK
```

### TASK-012 验证排序及跨次确定性

- 所属工作包：P5
- 开发目标：排除哈希顺序和可变状态干扰
- 前置依赖：TASK-011
- 允许文件：修改 tests/test_orders.py
- 实施内容：同一合成输入重复调用并以两个显式哈希种子启动独立项目解释器，比较解析后的结果。覆盖合法及空 ID、重复、同 ID 多问题。增加本地连接拦截断言及输入快照，供离线复核
- 禁止操作及边界：不依赖 JSON 对象键顺序，不读取或转储凭证环境，不设全局配置
- 对应 REQ：REQ-001、REQ-002、REQ-005、REQ-006、REQ-008、REQ-009、REQ-010、REQ-012
- 对应 AC：AC-008、AC-011、AC-015、AC-013
- 对应 T：T-008、T-011、T-015、T-013
- 测试及验收方法：运行 U，对照 SPEC §6 逐级检查 ID、码表、来源、索引、字段和 isolated_ids 顺序
- 完成条件：两进程和重复调用的数组完全一致，T-008 金额问题在前，T-015 缺键按 order_id、amount、status 排列
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:18:32.4791671+08:00
- 完成时间：2026-12-23T12:19:17.3093898+08:00
- P5 授权，前置 TASK-011 已通过。Windows PowerShell，项目 .venv Python 3.13.14。仅修改 tests/test_orders.py。全量 58/58，P5 新增 15 个方法、40 个 subTest，总计 145 个 subTest。种子 17、953 独立项目进程哈希探针不同，解析结果及明细顺序一致。重复调用、输入快照、结果独立性和进程内连接及地址解析拦截断言通过。未执行 P6 环境及性能验收。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import unittest, collections
counts=collections.Counter()
class Results(unittest.TestResult):
 def addSubTest(self,test,subtest,err):
  super().addSubTest(test,subtest,err)
  if err is None: counts[type(test).__name__]+=1
r=Results()
unittest.defaultTestLoader.discover('tests').run(r)
print(r,counts)
assert r.wasSuccessful() and not r.skipped and r.testsRun==58"
<__main__.Results run=58 errors=0 failures=0> Counter({'PublicTests': 33, 'SourceScanTests': 24, 'AmountCompatibilityTests': 21, 'PrecheckTests': 21, 'ReconciliationTests': 18, 'IsolationTests': 9, 'DuplicateTests': 4, 'MatchingTests': 4, 'SummaryTests': 4, 'ContractTests': 3, 'DeterminismTests': 2, 'FailureTests': 2})
``` 无跳过、失败或重试。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_balanced_nonempty_and_comparison_evidence (test_orders.ContractTests.test_balanced_nonempty_and_comparison_evidence) ... ok
test_frozen_examples (test_orders.ContractTests.test_frozen_examples) ... ok
test_order_repetition_and_no_connections (test_orders.DeterminismTests.test_order_repetition_and_no_connections) ... ok
test_t015_missing_field_order (test_orders.DeterminismTests.test_t015_missing_field_order) ... ok
test_two_hash_seeds (test_orders.DeterminismTests.test_two_hash_seeds) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_exit_and_interrupt_propagate (test_orders.FailureTests.test_exit_and_interrupt_propagate) ... ok
test_failure_after_differences_then_recovery (test_orders.FailureTests.test_failure_after_differences_then_recovery) ... ok
test_precheck_stops_before_scan (test_orders.FailureTests.test_precheck_stops_before_scan) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_balanced_and_empty (test_orders.PublicTests.test_balanced_and_empty) ... ok
test_comparison_cases (test_orders.PublicTests.test_comparison_cases) ... ok
test_field_errors_and_strict_ids (test_orders.PublicTests.test_field_errors_and_strict_ids) ... ok
test_multiple_errors_and_full_isolation (test_orders.PublicTests.test_multiple_errors_and_full_isolation) ... ok
test_precheck_errors (test_orders.PublicTests.test_precheck_errors) ... ok
test_repeat_and_reverse (test_orders.PublicTests.test_repeat_and_reverse) ... ok
test_scope_and_exclusions (test_orders.PublicTests.test_scope_and_exclusions) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 58 tests in 0.225s

OK
```

### TASK-013 验证容量及整体错误优先级

- 所属工作包：P6
- 开发目标：从公开接口确认每侧容量边界
- 前置依赖：TASK-012
- 允许文件：修改 tests/test_orders.py
- 实施内容：双侧分别构造 0、1、9999、10000、10001 条，含全非法超限、元组和双侧同时出错
- 禁止操作及边界：本关不计时，不以过滤后长度判断
- 对应 REQ：REQ-001、REQ-009、REQ-012
- 对应 AC：AC-014
- 对应 T：T-014
- 测试及验收方法：运行 U 的容量子用例，比对TASK-003 预检与公开结果及 SPEC §5.2
- 完成条件：10000 条有效可处理，10001 条按侧报错，首错优先级及 ERROR 清空行为全部正确
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:23:08.4600280+08:00
- 完成时间：2026-12-23T12:23:50.0885134+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。前置 TASK-012 已完成。基线 58/58，tests/test_orders.py 仅追加 PublicCapacityTests，新增 2 个方法、18 个子用例后全量 60/60，无跳过。公开入口两侧边界及双满载符合预期，十种整体错误均返回完整 ERROR 且扫描未调用。此处只核验功能边界。

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v

----------------------------------------------------------------------
Ran 58 tests in 0.229s

OK
```

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_accepted_sizes_and_exact_business_results (test_orders.PublicCapacityTests.test_accepted_sizes_and_exact_business_results) ... ok
test_rejections_stop_before_scan (test_orders.PublicCapacityTests.test_rejections_stop_before_scan) ... ok

----------------------------------------------------------------------
Ran 60 tests in 0.410s

OK
```

### TASK-014 准备独立性能测量工具

- 所属工作包：P6
- 开发目标：保证计时数据和期望可复现
- 前置依赖：TASK-012
- 允许文件：新建 tests/benchmark_orders.py
- 实施内容：按 PLAN §9 用标准库构造三组各侧 10000 条样本；计时覆盖完整函数返回，生成样本和断言置于计时外，记录每次耗时和环境
- 禁止操作及边界：不修改业务及单元测试文件，不将试跑当正式成绩
- 对应 REQ：REQ-001、REQ-009、REQ-012
- 对应 AC：AC-014
- 对应 T：T-014
- 测试及验收方法：用项目解释器单独导入测量模块，验证导入无副作用；逐组试跑一次并核对第 4 节预期
- 完成条件：三组样本规模和结果正确，预热与正式测量分离，可逐次报告
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:23:58.5037404+08:00
- 试跑失败时间：2026-12-23T12:24:56.6073988+08:00
- 首次工具验证失败，前置 TASK-012 已通过，导入检查通过。项目 .venv Python 3.13.14。新建 tests/benchmark_orders.py。命令 .\.venv\Scripts\python.exe -B -m tests.benchmark_orders --trial 退出码 1。A、B 试跑通过，C 预期元组缺 B 总额，verify 第 66 行 ValueError: not enough values to unpack (expected 6, got 5)。未执行正式计时。
- 重试开始时间：2026-12-23T12:25:05.0074345+08:00
- 完成时间：2026-12-23T12:25:23.0596928+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。仅在测量工具内补齐 C 组 B 侧总额 10000×2=20000，保留首次失败记录。重试导入无引擎调用或输出。三组各侧 10000 条均通过完整业务校验，试跑不计正式成绩。SHA-256 E6BE129CAC1CE2510093A5E0440F54F3FC9974608328463297AEC5AB712228E7

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import contextlib,io,pathlib,unittest.mock as m
from src import reconciliation
buf=io.StringIO()
with m.patch.object(reconciliation,'reconcile_orders') as engine,contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):
 import tests.benchmark_orders as b
engine.assert_not_called()
assert not buf.getvalue() and pathlib.Path(b.__file__).resolve()==pathlib.Path('tests/benchmark_orders.py').resolve()
print('local module; no calls or output')"
local module; no calls or output
```

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m tests.benchmark_orders --trial
{"os": "Windows 10.0 build 26300", "python": "3.13.14", "cpu": "13th Gen Intel(R) Core(TM) i7-1355U", "logical_cpus": 12, "physical_bytes": 16849256448}
A trial OK ('PASS', 10000, 0, 0, 0, 10000)
B trial OK ('ISSUES', 20000, 20000, 0, 20000, 10000)
C trial OK ('ISSUES', 10000, 20000, -10000, 10000, 20000)
```

### TASK-015 复核离线隔离与可复现性

- 所属工作包：P6
- 开发目标：确认无外部依赖或输入污染
- 前置依赖：TASK-013、TASK-014
- 允许文件：无（只读）
- 实施内容：在无凭证、断网环境复跑合成用例，检查导入、网络访问、追踪行为和调用前后输入
- 禁止操作及边界：不查看密钥，不修改系统网络设置；缺少隔离条件时标 BLOCKED
- 对应 REQ：REQ-001、REQ-010、REQ-012
- 对应 AC：AC-013、AC-011
- 对应 T：T-013、T-011
- 测试及验收方法：离线运行 U 两次，检查连接拦截或隔离记录，核对相同输入业务输出
- 完成条件：无外部访问尝试、追踪和真实数据，输入与业务输出复核一致
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:25:25.5150578+08:00
- 完成时间：2026-12-23T12:25:57.0685898+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。前置 TASK-013、014 已通过，只读。四个文件静态导入限标准库和项目代码。进程只传 SystemRoot 与哈希种子，-S 排除 site 初始化。两轮全套各 60/60，含 17、953 子进程。C 组合成输入未变，两次输出摘要相同，监控到的连接、解析、发送及数据库事件为零。无真实 API 或追踪依赖证据。限进程内审计与模拟，未验证系统级断网。

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -S -c "import ast,pathlib,sys
for name in ['src/reconciliation.py','tests/test_reconciliation.py','tests/test_orders.py','tests/benchmark_orders.py']:
 tree=ast.parse(pathlib.Path(name).read_text(encoding='utf8'))
 imports={x.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for x in n.names}
 imports.update(n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom))
 print(name,sorted(imports))
 assert imports <= sys.stdlib_module_names|{'src'}"
src/reconciliation.py ['copy', 'dataclasses']
tests/test_reconciliation.py ['src', 'unittest']
tests/test_orders.py ['copy', 'inspect', 'json', 'os', 'pathlib', 'src', 'subprocess', 'sys', 'unittest']
tests/benchmark_orders.py ['argparse', 'ctypes', 'json', 'os', 'pathlib', 'src', 'statistics', 'sys', 'time', 'winreg']
```

命令与终端摘要（退出码 0）

```text
.\.venv\Scripts\python.exe -B -S -c "import os, subprocess, sys
guard = '''import sys
blocked=[]
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.getnameinfo','socket.sendto','socket.sendmsg','sqlite3.connect','http.client.connect','urllib.Request'):
        blocked.append(event)
        raise RuntimeError('offline guard')
sys.addaudithook(guard)
'''
runner = '''import unittest, subprocess, sys, json, hashlib, copy
real = subprocess.run
seeds=[]
def guarded(cmd, **kw):
    assert cmd[:3]==[sys.executable,'-B','-c']
    seeds.append(kw['env']['PYTHONHASHSEED'])
    return real([sys.executable,'-S','-B','-c',hook+cmd[3]+chr(10)+'assert not blocked'], **kw)
subprocess.run=guarded
suite=unittest.defaultTestLoader.discover('tests')
r=unittest.TextTestRunner(verbosity=0).run(suite)
assert r.testsRun==60 and r.wasSuccessful() and not r.skipped and seeds==['17','953']
from tests import benchmark_orders as bench
from src.reconciliation import reconcile_orders
a,b=bench.make_inputs('C')
before=copy.deepcopy((a,b))
res=reconcile_orders(a,b)
bench.verify('C',res)
assert before==(a,b) and not blocked
print('network/db attempts',len(blocked),'nested seeds',seeds,'input unchanged')
print(hashlib.sha256(json.dumps(res,sort_keys=True).encode()).hexdigest())
'''
digests=[]
for seed in ('13','71'):
    env={'SystemRoot':os.environ['SystemRoot'],'PYTHONHASHSEED':seed}
    child=subprocess.run([sys.executable,'-B','-S','-c',guard+'hook='+repr(guard)+chr(10)+runner],env=env,capture_output=True,text=True)
    print(seed,child.returncode,child.stdout,child.stderr)
    child.check_returncode()
    digests.append(child.stdout.strip().splitlines()[-1])
assert len(set(digests))==1"
13 0 network/db attempts 0 nested seeds ['17', '953'] input unchanged
cdf2d52235cccc4e7559847131a4450632e4ce62e12d84e1d5e0931854b3b64e
 ----------------------------------------------------------------------
Ran 60 tests in 0.385s

OK

71 0 network/db attempts 0 nested seeds ['17', '953'] input unchanged
cdf2d52235cccc4e7559847131a4450632e4ce62e12d84e1d5e0931854b3b64e
 ----------------------------------------------------------------------
Ran 60 tests in 0.323s

OK
```

### TASK-016 执行全量功能与兼容回归

- 所属工作包：P6
- 开发目标：核对原有行为及全部功能分支
- 前置依赖：TASK-013、TASK-014
- 允许文件：无（只读）
- 实施内容：运行 R 和 U，以 PLAN §10 逐例登记公开入口结果及补充断言，T-014 此处核对功能边界
- 禁止操作及边界：不修改代码或测试，不用功能通过代替性能证据
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-005、REQ-006、REQ-007、REQ-008、REQ-009、REQ-010、REQ-011、REQ-012
- 对应 AC：AC-001、AC-002、AC-003、AC-004、AC-005、AC-006、AC-007、AC-008、AC-009、AC-010、AC-011、AC-012、AC-013、AC-014、AC-015、AC-016、AC-017
- 对应 T：T-001、T-002、T-003、T-004、T-005、T-006、T-007、T-008、T-009、T-010、T-011、T-012、T-013、T-014、T-015、T-016、T-017
- 测试及验收方法：比较 TASK-001 基线、原测试及当前运行输出，逐例核对退出码和跳过数
- 完成条件：所有功能断言通过，无跳过，原套件行为一致，T-014 性能另由 TASK-017 验收
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:25:59.2057940+08:00
- 完成时间：2026-12-23T12:26:31.1733450+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。前置 TASK-013、014 已通过，只读。原 R 3/3 与 TASK-001 基线一致，U 60/60、163 个 subTest，无跳过。签名、返回精确类型、异常消息与优先级、公开七键、九类问题（test_mixed_all_categories_and_independence）及五种整体错误（四种预检和 EXECUTION_FAILED）均通过。逐行比对 PRD、SPEC、PLAN、TASKS 冻结关系及实际运行方法。以下为需求证据映射，不代表代码覆盖率。REQ-001、009、012 关联的 T-014 性能仍待 TASK-017。

| 验收与测试 | 需求 | 决策 | 实际运行方法 | 判定 |
|---|---|---|---|---|
| AC-001 / T-001 | REQ-001、REQ-007、REQ-008、REQ-009 | Q01 Q10 | test_balanced_and_empty | 通过 |
| AC-002 / T-002 | REQ-002、REQ-009 | Q02 Q03 Q04 Q06 D02 | test_field_errors_and_strict_ids、test_invalid_fields | 通过 |
| AC-003 / T-003 | REQ-003 | Q05 D04 | test_repeat_and_reverse、test_single_source_and_reverse | 通过 |
| AC-004 / T-004 | REQ-004 | Q08 D05 D06 | test_bidirectional_missing_evidence、test_missing_and_zero | 通过 |
| AC-005 / T-005 | REQ-005、REQ-007、REQ-008 | Q07 Q09 | test_signed_and_cancelling_differences、test_comparison_cases | 通过 |
| AC-006 / T-006 | REQ-006 | Q04 D05 | test_independent_field_comparisons、test_status_and_two_issues_one_order | 通过 |
| AC-007 / T-007 | REQ-007 | Q07 | test_signed_and_cancelling_differences | 通过 |
| AC-008 / T-008 | REQ-005、REQ-006、REQ-008 | Q09 D06 | test_balanced_nonempty_and_comparison_evidence、test_status_and_two_issues_one_order | 通过 |
| AC-009 / T-009 | REQ-002、REQ-003、REQ-004、REQ-007、REQ-008 | Q05 Q06 Q08 D03 D05 | test_t009_scope、test_scope_and_exclusions | 通过 |
| AC-010 / T-010 | REQ-009、REQ-010 | Q10 D07 | test_failure_after_differences_then_recovery、test_precheck_stops_before_scan | 通过 |
| AC-011 / T-011 | REQ-010、REQ-001 | Q01 Q11 | test_frozen_examples、test_balanced_nonempty_and_comparison_evidence、test_two_hash_seeds | 通过 |
| AC-012 / T-012 | REQ-011 | 兼容 | test_public_signature、test_keyword_results_and_exact_types、test_exact_errors_for_each_argument、test_expected_is_validated_first | 通过 |
| AC-013 / T-013 | REQ-012 | 离线 | test_order_repetition_and_no_connections、test_two_hash_seeds | 进程级通过，见 TASK-015 |
| AC-014 / T-014 | REQ-001、REQ-009、REQ-012 | Q01 Q12 D06 | test_accepted_sizes_and_exact_business_results、test_rejections_stop_before_scan | 容量通过，性能待 TASK-017 |
| AC-015 / T-015 | REQ-002、REQ-008、REQ-009 | D01 D02 Q06 | test_t015_missing_field_order、test_multiple_errors_and_full_isolation、test_unidentified_only | 通过 |
| AC-016 / T-016 | REQ-002、REQ-003、REQ-007、REQ-008 | D03 D04 D08 | test_all_isolated、test_t016_overlap_excludes_each_position_once | 通过 |
| AC-017 / T-017 | REQ-001、REQ-002、REQ-007 | Q02 Q03 Q04 D02 | test_field_errors_and_strict_ids、test_exact_ids_and_projection | 通过 |

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_reconciliation.py -v
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.001s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
test_exact_errors_for_each_argument (test_orders.AmountCompatibilityTests.test_exact_errors_for_each_argument) ... ok
test_expected_is_validated_first (test_orders.AmountCompatibilityTests.test_expected_is_validated_first) ... ok
test_keyword_results_and_exact_types (test_orders.AmountCompatibilityTests.test_keyword_results_and_exact_types) ... ok
test_public_signature (test_orders.AmountCompatibilityTests.test_public_signature) ... ok
test_balanced_nonempty_and_comparison_evidence (test_orders.ContractTests.test_balanced_nonempty_and_comparison_evidence) ... ok
test_frozen_examples (test_orders.ContractTests.test_frozen_examples) ... ok
test_order_repetition_and_no_connections (test_orders.DeterminismTests.test_order_repetition_and_no_connections) ... ok
test_t015_missing_field_order (test_orders.DeterminismTests.test_t015_missing_field_order) ... ok
test_two_hash_seeds (test_orders.DeterminismTests.test_two_hash_seeds) ... ok
test_noncontiguous_groups_and_independent_evidence (test_orders.DuplicateTests.test_noncontiguous_groups_and_independent_evidence) ... ok
test_repeated_on_both_sides_with_invalid_amount (test_orders.DuplicateTests.test_repeated_on_both_sides_with_invalid_amount) ... ok
test_same_ids_once_per_source (test_orders.DuplicateTests.test_same_ids_once_per_source) ... ok
test_single_source_and_reverse (test_orders.DuplicateTests.test_single_source_and_reverse) ... ok
test_exit_and_interrupt_propagate (test_orders.FailureTests.test_exit_and_interrupt_propagate) ... ok
test_failure_after_differences_then_recovery (test_orders.FailureTests.test_failure_after_differences_then_recovery) ... ok
test_precheck_stops_before_scan (test_orders.FailureTests.test_precheck_stops_before_scan) ... ok
test_both_directions_with_valid_remainder (test_orders.IsolationTests.test_both_directions_with_valid_remainder) ... ok
test_empty_inputs (test_orders.IsolationTests.test_empty_inputs) ... ok
test_exact_keys_and_no_comparison (test_orders.IsolationTests.test_exact_keys_and_no_comparison) ... ok
test_inputs_scans_and_calls_are_independent (test_orders.IsolationTests.test_inputs_scans_and_calls_are_independent) ... ok
test_t009_missing_duplicate_and_invalid (test_orders.IsolationTests.test_t009_missing_duplicate_and_invalid) ... ok
test_t016_overlap_excludes_each_position_once (test_orders.IsolationTests.test_t016_overlap_excludes_each_position_once) ... ok
test_unidentified_positions_do_not_infer_id (test_orders.IsolationTests.test_unidentified_positions_do_not_infer_id) ... ok
test_bidirectional_missing_evidence (test_orders.MatchingTests.test_bidirectional_missing_evidence) ... ok
test_equal_and_isolated_orders (test_orders.MatchingTests.test_equal_and_isolated_orders) ... ok
test_independent_field_comparisons (test_orders.MatchingTests.test_independent_field_comparisons) ... ok
test_missing_zero_only_reports_absence (test_orders.MatchingTests.test_missing_zero_only_reports_absence) ... ok
test_two_problems_have_independent_original_evidence (test_orders.MatchingTests.test_two_problems_have_independent_original_evidence) ... ok
test_limits_and_priority (test_orders.PrecheckTests.test_limits_and_priority) ... ok
test_no_record_access (test_orders.PrecheckTests.test_no_record_access) ... ok
test_valid_sizes (test_orders.PrecheckTests.test_valid_sizes) ... ok
test_wrong_containers (test_orders.PrecheckTests.test_wrong_containers) ... ok
test_accepted_sizes_and_exact_business_results (test_orders.PublicCapacityTests.test_accepted_sizes_and_exact_business_results) ... ok
test_rejections_stop_before_scan (test_orders.PublicCapacityTests.test_rejections_stop_before_scan) ... ok
test_balanced_and_empty (test_orders.PublicTests.test_balanced_and_empty) ... ok
test_comparison_cases (test_orders.PublicTests.test_comparison_cases) ... ok
test_field_errors_and_strict_ids (test_orders.PublicTests.test_field_errors_and_strict_ids) ... ok
test_multiple_errors_and_full_isolation (test_orders.PublicTests.test_multiple_errors_and_full_isolation) ... ok
test_precheck_errors (test_orders.PublicTests.test_precheck_errors) ... ok
test_repeat_and_reverse (test_orders.PublicTests.test_repeat_and_reverse) ... ok
test_scope_and_exclusions (test_orders.PublicTests.test_scope_and_exclusions) ... ok
test_all_errors_on_one_row (test_orders.SourceScanTests.test_all_errors_on_one_row) ... ok
test_empty_source_is_independent (test_orders.SourceScanTests.test_empty_source_is_independent) ... ok
test_exact_ids_and_projection (test_orders.SourceScanTests.test_exact_ids_and_projection) ... ok
test_invalid_fields (test_orders.SourceScanTests.test_invalid_fields) ... ok
test_known_id_indexed_before_other_checks (test_orders.SourceScanTests.test_known_id_indexed_before_other_checks) ... ok
test_non_dict_and_missing_keys (test_orders.SourceScanTests.test_non_dict_and_missing_keys) ... ok
test_all_isolated (test_orders.SummaryTests.test_all_isolated) ... ok
test_balanced_and_empty (test_orders.SummaryTests.test_balanced_and_empty) ... ok
test_missing_and_zero (test_orders.SummaryTests.test_missing_and_zero) ... ok
test_mixed_all_categories_and_independence (test_orders.SummaryTests.test_mixed_all_categories_and_independence) ... ok
test_signed_and_cancelling_differences (test_orders.SummaryTests.test_signed_and_cancelling_differences) ... ok
test_status_and_two_issues_one_order (test_orders.SummaryTests.test_status_and_two_issues_one_order) ... ok
test_t009_scope (test_orders.SummaryTests.test_t009_scope) ... ok
test_unidentified_only (test_orders.SummaryTests.test_unidentified_only) ... ok
test_preserves_order_fields (test_orders.SyntheticFixtureTests.test_preserves_order_fields) ... ok
test_sources_and_calls_are_independent (test_orders.SyntheticFixtureTests.test_sources_and_calls_are_independent) ... ok
test_amounts (test_reconciliation.ReconciliationTests.test_amounts) ... ok
test_invalid_types (test_reconciliation.ReconciliationTests.test_invalid_types) ... ok
test_negative_amounts (test_reconciliation.ReconciliationTests.test_negative_amounts) ... ok

----------------------------------------------------------------------
Ran 60 tests in 0.379s

OK
```

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -c "import unittest, collections
counts=collections.Counter()
class Results(unittest.TestResult):
 def addSubTest(self,test,subtest,err):
  super().addSubTest(test,subtest,err)
  if err is None: counts[type(test).__name__]+=1
r=Results()
unittest.defaultTestLoader.discover('tests').run(r)
print(r,counts)
assert r.wasSuccessful() and not r.skipped and r.testsRun==60"
<__main__.Results run=60 errors=0 failures=0> Counter({'PublicTests': 33, 'SourceScanTests': 24, 'AmountCompatibilityTests': 21, 'PrecheckTests': 21, 'PublicCapacityTests': 18, 'ReconciliationTests': 18, 'IsolationTests': 9, 'DuplicateTests': 4, 'MatchingTests': 4, 'SummaryTests': 4, 'ContractTests': 3, 'DeterminismTests': 2, 'FailureTests': 2})
```

### TASK-017 执行独占性能验收

- 所属工作包：P6
- 开发目标：验证每组最慢一次也在 5 秒内
- 前置依赖：TASK-015、TASK-016
- 允许文件：无（只读）
- 实施内容：在本地项目环境独占执行 B，按第 4 节逐组预热和正式测量，逐次留存环境及数值
- 禁止操作及边界：禁止并行负载、移除排序、改阈值或只报均值
- 对应 REQ：REQ-001、REQ-009、REQ-012
- 对应 AC：AC-014
- 对应 T：T-014
- 测试及验收方法：检查 15 次正式结果及各组最大值，核对三组的完整性和金额统计
- 完成条件：每组全部结果正确且最大值 ≤ 5 秒，预热不计入成绩
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:26:32.6658311+08:00
- 完成时间：2026-12-23T12:26:51.9809677+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。前置 TASK-015、016 已通过。只读，独立最小环境进程以 runpy 运行本地 tests.benchmark_orders 的正式入口，进程内网络审计，无并行测试任务。未锁定整机、后台进程、CPU 或调度器。下述环境适用于全部样本，耗时单位秒。各组预热一次不计成绩，五次正式测量均逐次检查输出和证据，未删样本。A/B/C 最大值分别 0.033067200、0.072022100、0.066543000，均 ≤ 5 秒。AC-014 / T-014 / Q12 的性能部分通过。

命令与终端输出（退出码 0）

```text
.\.venv\Scripts\python.exe -B -S -c "import os,sys,subprocess
program='''import sys
blocked=[]
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.getnameinfo','socket.sendto','socket.sendmsg','sqlite3.connect','http.client.connect','urllib.Request'):
        blocked.append(event)
        raise RuntimeError('offline guard')
sys.addaudithook(guard)
import runpy
try:
    runpy.run_module('tests.benchmark_orders',run_name='__main__')
finally:
    print('blocked events',len(blocked))
    if blocked: raise RuntimeError('offline guard')
'''
sys.exit(subprocess.call([sys.executable,'-B','-S','-c',program],env={'SystemRoot':os.environ['SystemRoot']}))"
{"os": "Windows 10.0 build 26300", "python": "3.13.14", "cpu": "13th Gen Intel(R) Core(TM) i7-1355U", "logical_cpus": 12, "physical_bytes": 16849256448}
A warmup OK ('PASS', 10000, 0, 0, 0, 10000)
A 1 0.033067200 verified
A 2 0.028732900 verified
A 3 0.025869900 verified
A 4 0.030099800 verified
A 5 0.030737600 verified
A {"min": 0.025869900011457503, "median": 0.030099799972958863, "mean": 0.029701479990035296, "max": 0.033067199983634055}
B warmup OK ('ISSUES', 20000, 20000, 0, 20000, 10000)
B 1 0.049837000 verified
B 2 0.057692300 verified
B 3 0.065616400 verified
B 4 0.063754900 verified
B 5 0.072022100 verified
B {"min": 0.04983700008597225, "median": 0.06375490000937134, "mean": 0.0617845400236547, "max": 0.07202209997922182}
C warmup OK ('ISSUES', 10000, 20000, -10000, 10000, 20000)
C 1 0.066543000 verified
C 2 0.059910400 verified
C 3 0.059284500 verified
C 4 0.059889100 verified
C 5 0.063922100 verified
C {"min": 0.059284500079229474, "median": 0.05991039995569736, "mean": 0.06190981999970972, "max": 0.06654299993533641}
blocked events 0
```

### TASK-018 核验交付证据与追踪闭环

- 所属工作包：P6
- 开发目标：确认 PLAN §12 所有条件均有真实证据
- 前置依赖：TASK-017
- 允许文件：无（只读）
- 实施内容：按第 5 节核销每个 REQ、AC、T，审阅任务状态、变更清单、环境、回归、故障和性能记录，输出会话报告
- 禁止操作及边界：不补造证据、不改文档、不提交或发布
- 对应 REQ：REQ-001、REQ-002、REQ-003、REQ-004、REQ-005、REQ-006、REQ-007、REQ-008、REQ-009、REQ-010、REQ-011、REQ-012
- 对应 AC：AC-001、AC-002、AC-003、AC-004、AC-005、AC-006、AC-007、AC-008、AC-009、AC-010、AC-011、AC-012、AC-013、AC-014、AC-015、AC-016、AC-017
- 对应 T：T-001、T-002、T-003、T-004、T-005、T-006、T-007、T-008、T-009、T-010、T-011、T-012、T-013、T-014、T-015、T-016、T-017
- 测试及验收方法：逐项复核 TASK-001 至 TASK-017 的实际完成记录，交叉核对三份冻结文档和范围
- 完成条件：所有前置任务已通过，17 项测试均有真实结果，无遗漏、越权或未解决冲突
- 任务状态：COMPLETED
- 开始时间：2026-12-23T12:26:54.0398289+08:00
- 完成时间：2026-12-23T12:27:15.9702661+08:00
- P6 授权，项目根目录 Windows PowerShell，.venv Python 3.13.14。验收闭环。TASK-001 至 TASK-017 已逐卡核对状态和证据，TASK-005、006 共用 P3 补录回归。TASK-014 首次试跑失败已保留，修正后通过。TASK-016 证据表覆盖 12 项 REQ、17 对 AC/T、20 项规则。TASK-017 补齐 AC-014 性能，三组 15 次均通过。原接口 3 个原方法及 4 个兼容方法通过，公开契约、故障、排序、进程级隔离通过。无未解决阻塞，满足 V1.0 冻结实施验收。未测代码覆盖率、系统级网络隔离或整机独占；不构成独立代码评审或发布。
- 文件清单与 SHA-256 比对，仅新增测试工具，追加容量测试和本阶段状态记录。TASK-001 至 TASK-012 原文、全体任务目标及验收标准均未改变。以下为核验摘要。

| 文件 | SHA-256 |
|---|---|
| AGENTS.md | a92384aa23cf193901bb95a6f778a905e146a8d82c55c9bf12306bf204b377c3 |
| docs/PRD.md | c8f4b2ea05fdf203292796b89aa8a38af9586bb822632530ff2715568354c326 |
| docs/SPEC.md | df64197534e1b673141ed339267916b3466c8bf236403a51345b8f2fadc3215f |
| docs/PLAN.md | d32693f921a7fd22af2ea43a49bd7f0b1e571baff461f8a768b9e249c587e716 |
| src/reconciliation.py | 58a3339fb70cd6bd6050bcac306cfdbfd94f4090d52e25e2877fad6078f8e779 |
| tests/test_reconciliation.py | 3b78fca72ffcdbe7f4e97f9d551e3f139903187b5ee015e5bc8e59f4bdee7fb4 |
| tests/test_orders.py | 1d2ad29abd5658f73c68db307296d6776cc60a41e6dac89ed9dc2e3051c0e28b |
| tests/benchmark_orders.py | e6be129cac1ce2510093a5e0440f54f3fc9974608328463297aec5ab712228e7 |



