# Order Reconciliation Engine（订单对账引擎）技术规格 V1.1

CR-001、CR-002 · 设计交付，尚未实现。业务依据为 [PRD.md](PRD.md) 第 6 节与第 9 节。本文固定技术契约，样本均为本地模拟数据。

## 1. 接口与兼容性

| 调用路径 | 签名 | 约定 |
|---|---|---|
| src.reconciliation.reconcile_orders | `reconcile_orders(orders_a: list[object], orders_b: list[object]) -> dict[str, object]` | 同步、无外部依赖，不改写输入。位置或关键字参数依次对应 A、B。类型标注不替代运行期校验。 |
| src.reconciliation.reconcile_amount | `reconcile_amount(expected: int, actual: int) -> dict` | 原样保留调用路径、关键字、返回及异常。 |

单笔函数依次校验 expected、actual。布尔或非整数抛 TypeError（参数名后接 “ must be an integer”），负整数抛 ValueError（参数名后接 “ must be non-negative”）。返回 expected、actual 原值，difference 为前者减后者，matched 为差额等于零的布尔值。批量函数独立处理记录错误，避免单笔异常中断整批。

## 2. 输入数据模型与校验（Q01–Q04、Q12、D01–D03）

两侧均为 Python list，长度各为 0 至 10000，按原始元素数检查，不能先过滤。记录为 dict。仅提取下列必需键，额外键不参与业务判断或输出，避免回传任意对象。按 Python 内置类型的 isinstance 语义判断，金额显式排除 bool。

| 键 | 合法域 | 校验失败 |
|---|---|---|
| order_id | str，非空、仅 Unicode 标量，且与自身 strip() 结果相等。保留内部空白、前导零、大小写及 Unicode 原序列 | INVALID_ID |
| amount | int 且非 bool，0 ≤ amount ≤ 100000000000，模拟单位，无币种，不经浮点数运算 | INVALID_AMOUNT |
| status | str，精确等于「已付款」或「待付款」 | INVALID_STATUS |

不自动修剪、转换类型、替换别名或规范化 Unicode。键缺失仅报该键 MISSING_FIELD，值为 None 属于存在但非法。三个键独立检查。非字典只报 NOT_DICT。所有记录位置为 (source, index)，index 从 0 开始。无合法 ID 的记录不创建替代键。

### 2.1 字段判定顺序

先按 5.2 预检，再判记录类型，再按 order_id、amount、status 独立处理缺键和已给值。输出顺序仍按第 6 节。错误不得短路其他必需字段。

- ID 在 isinstance(value, str) 成立后用 str.__str__(value) 取原生码点，确认非空、无首尾空白且每个 ord 不在闭区间 0xD800 至 0xDFFF。先通过全部检查才允许哈希或登记。成对代理也非法，每个非法 ID 字段只产生一个 INVALID_ID。其 source 为原侧，indices 为 [原索引]，field 为 order_id，order_id、a、b 为 null。同记录其他问题也不携带该 ID，不回显到范围或诊断。无效位置只记一次。付款状态同样在字符串投影后比较。合法 ID 不裁剪、不折叠大小写、不规范化。
- 金额缺键仅报缺键。存在时先排除 bool 并要求 isinstance(value, int)，通过才调用 int.__int__(value) 取得原生 int。随后先判小于 0，再判大于 M = 100000000000。类型不合或任一越界均仅报一次 INVALID_AMOUNT，使用原位置，不格式化被拒值。只对投影值运算、比较或输出；禁止依赖子类重载、浮点或字符串转换，不改 Python 全局整数安全设置。合法 ID 的越界记录仍参与 R 和 F 的计算，按第 3 节双侧排除。
- 仅以 Python 实参为准。合法补充字符解码为一个标量即接受，不推断报文原始转义。外部 JSON 解析失败归未来 API 层。单笔接口无 M 限制。批量输入域与版本常量相对旧版存在不兼容变化。

## 3. 算法流程与隔离（Q05–Q06、D03–D05）

1. 校验容器、容量。按第 5 节优先级返回整体错误。
2. 顺序扫描 A、B。每个来源维护映射 ID → 原始索引列表；另存有效字段、逐字段问题、无合法 ID 的位置集合 U 及有合法 ID 的非法记录 ID 集合 F。**先登记合法 ID，再处理其他字段的错误**。无合法 ID 的字典仍检查其他键。
3. 对每个来源的每个索引列表，长度大于 1 则生成一个 DUPLICATE_ID，附全部索引。两侧重复 ID 的并集为 R。隔离集合 H = F ∪ R。重复且非法时两类问题均保留。
4. 排除 U 和双侧所有 ID ∈ H 的记录。按位置去重统计排除数。被连带隔离的有效记录不另生成问题。无合法 ID 的记录不阻止其他合法 ID 独立参与匹配。
5. 对剩余两侧 ID 并集逐个处理。单侧存在只生成 MISSING_ORDER。双侧存在则独立比较金额和状态，允许同时生成两项问题。每个 ID 仅汇总一次。
6. 按第 4 节汇总，排序并生成全新字典。正常完成时 issues 为空为 PASS，否则 ISSUES。发生系统执行失败即丢弃中间业务内容，按第 5 节返回 ERROR。

选择两遍处理使后出现的重复或非法记录也能隔离先前记录，不需要撤销已累计金额。索引列表保留全部重复证据，集合保证订单计数去重。

## 4. 数学公式与统计范围（Q07–Q09、D04–D08）

设 V_A、V_B 为排除后的来源 ID 集合，I = V_A ∪ V_B。对 i ∈ I，aᵢ、bᵢ 取对应金额，缺失侧仅在公式中取 0。待付款与已付款同样计入。

| 字段 | 定义 |
|---|---|
| total_a、total_b | Σ aᵢ、Σ bᵢ |
| net_difference | Σ (aᵢ − bᵢ) = total_a − total_b |
| absolute_difference | Σ abs(aᵢ − bᵢ)，应 ≥ abs(net_difference) |
| included_orders | I 的基数，含单侧有效订单 |
| issue_orders | issues 中不同非 null order_id 的数量，含被隔离的合法 ID |
| unidentified_records | U 的位置数，非字典也计一条 |
| problem_counts | 每个 code 的明细条数，所有值之和等于 issues 长度 |
| excluded_a、excluded_b | 各来源中属于 U 或 ID ∈ H 的原始位置数 |
| complete | 成功完成且两侧排除数均为 0。仅缺失或比较差异仍为 true |

空集合求和为 0。双空 PASS 且完整；非空但无纳入订单时 ISSUES 且不完整，仍返回零金额与真实问题数。ERROR 不计算这些指标。范围可由原始输入、H 和无合法 ID 的问题位置复核。

### 4.1 结果上界证明

N=10000。每个纳入 ID 的两侧值 a、b 均在 [0,M]，单个差额在 [−M,M]。每侧至多 N 个贡献，故 0 ≤ A,B ≤ NM = 10¹⁵，净差 A−B ∈ [−10¹⁵,10¹⁵]。逐笔 abs(a−b) ≤ a+b，所以绝对差之和 ≤ A+B ≤ 2NM = 2000000000000000，满额且不相交时取等。单侧满额、对端空可达净差两极。原索引 ≤9999，记录和 ID 数 ≤20000。按每条最多三个字段问题及一个重复问题、每个并集 ID 最多两项比较或缺失问题宽估，总数 ≤120000。

所有返回整数绝对值不超过 16 位十进制数且小于 2⁵³−1 = 9007199254740991，标准 Python JSON 可编码，JavaScript Number 可精确表示。此证明仅适用当前批量结果，不覆盖原始无效输入、外部跨批累加或单笔接口。

## 5. 异常分类与错误优先级（Q10、D01、D02、D07）

### 5.1 业务问题

每行定义一个问题码及生成单位。source 在缺失问题中指缺失侧。比较问题用 a、b 同时保存两侧证据。

| code | 生成单位 | source / indices | field |
|---|---|---|---|
| NOT_DICT | 每个非字典元素 | 原侧 / 单索引 | null |
| MISSING_FIELD | 每个缺少的必需键 | 原侧 / 单索引 | 缺少的键 |
| INVALID_ID | 每个非法 ID 值 | 原侧 / 单索引 | order_id |
| INVALID_AMOUNT | 每个非法金额值 | 原侧 / 单索引 | amount |
| INVALID_STATUS | 每个非法状态值 | 原侧 / 单索引 | status |
| DUPLICATE_ID | 每个重复的来源与 ID 组合 | 原侧 / 全部原索引升序 | order_id |
| MISSING_ORDER | 每个单侧 ID | 缺失侧 / 空数组 | null |
| AMOUNT_MISMATCH | 每个双侧金额不同的 ID | null / 空数组 | amount |
| STATUS_MISMATCH | 每个双侧状态不同的 ID | null / 空数组 | status |

### 5.2 整体错误

先检查两侧容器，再检查两侧长度，每轮 A 优先于 B。仅返回首个整体错误，避免同一输入出现不稳定的错误码。系统故障发生时立即返回执行失败。reason 使用下表固定文本，禁止拼入原始数据、异常堆栈或凭证。

| code | 条件 | reason |
|---|---|---|
| INVALID_INPUT_A | A 非列表 | A 必须为列表 |
| INVALID_INPUT_B | B 非列表 | B 必须为列表 |
| LIMIT_EXCEEDED_A | A 超限 | A 超过 10000 条 |
| LIMIT_EXCEEDED_B | B 超限 | B 超过 10000 条 |
| EXECUTION_FAILED | 本地系统执行失败 | 本地对账执行失败 |

## 6. 返回 JSON 契约与确定性排序（Q11）

所有键始终存在，禁止附加键。下文整数均为 JSON 整数，计数、索引与金额非负，净差异允许负值。布尔值与整数严格分开。批量金额及汇总上界见第 4.1 节。三态都使用新版本，严格比较精确类型。

| 顶层字段 | 类型及约束 |
|---|---|
| schema_version | 字符串常量 "1.1" |
| status | 字符串 PASS、ISSUES 或 ERROR |
| complete | 布尔值，ERROR 固定 false |
| summary | 正常为第 4 节前七行定义的八个键，除 problem_counts 外均为整数。problem_counts 为第 5.1 节九个码到整数的完整对象，零值不省略。ERROR 为 null |
| scope | 正常为 input_a、input_b（原始长度）、excluded_a、excluded_b 四个整数和 isolated_ids（H 的有序字符串数组）。ERROR 为 null |
| issues | 问题对象数组，PASS 和 ERROR 固定为空 |
| error | PASS、ISSUES 为 null。ERROR 为仅含字符串 code、reason 的对象，见第 5.2 节 |

每个问题固定七键。code 为第 5.1 节字符串，source 为 "A"、"B" 或 null，indices 为整数数组，order_id 为合法原字符串或无法识别时的 null，field 为必需键名或 null。a、b 各为 null 或仅含 index（整数）、amount（整数）、status（合法字符串）的对象。仅缺失及双侧差异问题填入实际存在侧的对象，其余均为 null。非法原值不回显。

isolated_ids 按 Unicode 码点升序。issues 按以下元组升序，数组按元素字典序比较，短前缀在前。先排合法 ID（码点升序），再排 null ID；同 ID 按第 5.1 节表序、source（A、B、null）、indices、field（order_id、amount、status、null）。这些键足以区分每个问题。固定顺序便于跨次复核，不依赖集合遍历顺序。JSON 对象键顺序无语义。

### 6.1 双空列表

```json
{
  "schema_version": "1.1",
  "status": "PASS",
  "complete": true,
  "summary": {
    "total_a": 0,
    "total_b": 0,
    "net_difference": 0,
    "absolute_difference": 0,
    "included_orders": 0,
    "issue_orders": 0,
    "unidentified_records": 0,
    "problem_counts": {
      "NOT_DICT": 0,
      "MISSING_FIELD": 0,
      "INVALID_ID": 0,
      "INVALID_AMOUNT": 0,
      "INVALID_STATUS": 0,
      "DUPLICATE_ID": 0,
      "MISSING_ORDER": 0,
      "AMOUNT_MISMATCH": 0,
      "STATUS_MISMATCH": 0
    }
  },
  "scope": {
    "input_a": 0,
    "input_b": 0,
    "excluded_a": 0,
    "excluded_b": 0,
    "isolated_ids": []
  },
  "issues": [],
  "error": null
}
```

### 6.2 非法金额导致双侧隔离

A 为 K1:−1、K2:5，B 为 K1:10、K2:5，均已付款。对应 AC-009 第三例。仅 K2 纳入。

```json
{
  "schema_version": "1.1",
  "status": "ISSUES",
  "complete": false,
  "summary": {
    "total_a": 5,
    "total_b": 5,
    "net_difference": 0,
    "absolute_difference": 0,
    "included_orders": 1,
    "issue_orders": 1,
    "unidentified_records": 0,
    "problem_counts": {
      "NOT_DICT": 0,
      "MISSING_FIELD": 0,
      "INVALID_ID": 0,
      "INVALID_AMOUNT": 1,
      "INVALID_STATUS": 0,
      "DUPLICATE_ID": 0,
      "MISSING_ORDER": 0,
      "AMOUNT_MISMATCH": 0,
      "STATUS_MISMATCH": 0
    }
  },
  "scope": {
    "input_a": 2,
    "input_b": 2,
    "excluded_a": 1,
    "excluded_b": 1,
    "isolated_ids": [
      "K1"
    ]
  },
  "issues": [
    {
      "code": "INVALID_AMOUNT",
      "source": "A",
      "indices": [
        0
      ],
      "order_id": "K1",
      "field": "amount",
      "a": null,
      "b": null
    }
  ],
  "error": null
}
```

### 6.3 汇总阶段故障

```json
{
  "schema_version": "1.1",
  "status": "ERROR",
  "complete": false,
  "summary": null,
  "scope": null,
  "issues": [],
  "error": {
    "code": "EXECUTION_FAILED",
    "reason": "本地对账执行失败"
  }
}
```

## 7. 边界条件与性能验收（Q12）

- 两侧独立限长。原始长度 10000 可接受，10001 拒绝，包括重复或非法元素。两侧均非法时按第 5.2 节。空对非空按逐单缺失处理，零金额也报缺失。
- n 为总记录数，p 为问题数。标量扫描额外耗时与 ID 总码点数成正比，不设 ID 长度上限，保留资源耗尽风险。常规键长和整数位数下，哈希扫描预期 O(n)，排序总时间 O((n+p) log(n+p+1))，空间 O(n+p)。不做两侧笛卡尔积。超长字符串和大整数的运算成本另计。
- 本地 Windows 项目 .venv，断网、无追踪。每侧 10000 条，分别测同 ID 同金额、完全不相交、同 ID 金额与状态均不同三组。第 i 条 ID 为 K 加十进制 i（0 至 9999），不相交时 B 改用 L 前缀。默认金额 1 已付款，第三组 B 为 2 待付款。
- 依次预期 PASS、ISSUES、ISSUES，均完整。纳入数分别为 10000、20000、10000，问题数为 0、20000、20000，净差异为 0、0、−10000，绝对差异为 0、20000、10000。
- 计时采用单调高精度时钟，从调用前到返回完整字典，包含校验和排序，排除造数及外部序列化。每组预热一次、实测五次，逐次记录耗时及 CPU、内存、系统和 Python 版本。以每组最大值 ≤ 5 秒验收，便于发现慢次。目标待实测，不作为运行时超时错误。

## 8. 确定性测试用例与需求追踪矩阵

每行独立执行，输入按 PRD 第 9 节简写。除特别说明外，出现业务问题即 ISSUES，无问题即 PASS。每例同时核对第 4 至 6 节不变量、完整性和问题计数。仅使用本地合成数据和本地故障模拟。

| 测试 | 验收 | 需求 | 依据 | 输入及预期 |
|---|---|---|---|---|
| T-001 | AC-001 | REQ-001、REQ-007、REQ-008、REQ-009 | Q01 Q10 | A 为 K1:100、K2:50，B 顺序相反。PASS，两侧各 150，净差异、绝对差异和异常订单数均为 0，完整。 |
| T-002 | AC-002 | REQ-002、REQ-009 | Q02 Q03 Q04 Q06 D02 | A 单条分别改为空 ID、金额 1.5、状态 X，B 空。各为 ISSUES，定位 A[0] 对应字段，不完整。无效 ID 数依次为 1、0、0。 |
| T-003 | AC-003 | REQ-003 | Q05 D04 | A 两条 K1，B 一条 K1。仅 A 有一个重复问题，三条均隔离。交换来源后仅 B 报重复。 |
| T-004 | AC-004 | REQ-004 | Q08 D05 D06 | A 仅 K1:30，B 仅 K2:20。分别缺 B、缺 A，仅两个缺失问题。净 10，绝对 50，完整。 |
| T-005 | AC-005 | REQ-005、REQ-007、REQ-008 | Q07 Q09 | K1 在 A 为 100、B 为 90。仅金额差异，异常订单 1，两侧总额 100、90，净 +10，绝对 10。 |
| T-006 | AC-006 | REQ-006 | Q04 D05 | K1 两侧各 10，A 已付款、B 待付款。仅一项状态差异，保留两值，金额差异为 0。 |
| T-007 | AC-007 | REQ-007 | Q07 | K1、K2 在 A 为 100、50，在 B 为 90、60。各侧 150，净 0，绝对 20。 |
| T-008 | AC-008 | REQ-005、REQ-006、REQ-008 | Q09 D06 | K1 在 A 为 10 已付款、B 为 20 待付款，K2 两侧各 5。金额与状态问题各 1，异常订单 1，净 −10，绝对 10，完整。 |
| T-009 | AC-009 | REQ-002、REQ-003、REQ-004、REQ-007、REQ-008 | Q05 Q06 Q08 D03 D05 | 两侧各 K1:10、K2:5。分别移除 B 的 K1、追加 A 的 K1:10、将 A 的 K1 改为负数。三例两侧总额依次为 (15,5)、(5,5)、(5,5)，仅首例完整。后两例无缺失。 |
| T-010 | AC-010 | REQ-009、REQ-010 | Q10 D07 | AC-006 返回 ISSUES。对同样输入模拟汇总中途故障，须返回 ERROR、系统错误码和脱敏原因，汇总 null、明细空、完整性 false。 |
| T-011 | AC-011 | REQ-010、REQ-001 | Q01 Q11 | 对 AC-001、008、010 故障结果核验 JSON 往返、版本、字段类型和顺序规则。同一输入重复运行得到相同结果。 |
| T-012 | AC-012 | REQ-011 | 兼容 | 原 tests/test_reconciliation.py 无需修改即可通过。以 expected=60、actual=90 调用原函数，四字段对应 60、90、−30、False，并保持原异常行为。 |
| T-013 | AC-013 | REQ-012 | 离线 | 断网、无凭证环境用合成订单重复验收，业务结果一致，无真实数据、外部调用或追踪发送。 |
| T-014 | AC-014 | REQ-001、REQ-009、REQ-012 | Q01 Q12 D06 | 双空为 PASS，金额和计数全零且完整。任一侧非列表或 10001 条均 ERROR。每侧 10000 条合法订单可处理，按 SPEC 实测 5 秒目标。 |
| T-015 | AC-015 | REQ-002、REQ-008、REQ-009 | D01 D02 Q06 | A 为 [None, 空字典, K1:5]，B 为 K1:5。类型错误 1、缺字段 3，定位 A[0] 和 A[1]。无合法 ID 记录 2，异常订单 0，两侧各 5，ISSUES 且不完整。 |
| T-016 | AC-016 | REQ-002、REQ-003、REQ-007、REQ-008 | D03 D04 D08 | A 为 K1:10、K1:−1、K1:20，B 为 K1:10、K1:20。重复问题 2，非法金额 1，异常订单 1，五条全隔离，ISSUES，纳入 0，金额全零且不完整。 |
| T-017 | AC-017 | REQ-001、REQ-002、REQ-007 | Q02 Q03 Q04 D02 | A 的 ID 依次为 01、1、a、A（均为字符串），金额均为 0，B 复制 A。四个独立订单，PASS。另测首尾空白、类型和状态边界，按 SPEC 逐项拒绝。 |

### 补充断言

- T-003、T-016：重复问题索引分别为 A[0,1]（交换后 B[0,1]）及 A[0,1,2]、B[0,1]。T-016 另有 A[1] 非法金额。H 仅 K1。
- T-004：K1 的 source 为 B，a 为 { "index": 0, "amount": 30, "status": "已付款" }，b 为 null。K2 反向。另以 A 单条 K1:0、B 空核验仅一个缺失问题且两项差异为 0。
- T-008：K1 的两个问题按 AMOUNT_MISMATCH、STATUS_MISMATCH 排列，均携带两侧索引 0 和对应原值。
- T-009：三例依次只有 MISSING_ORDER、DUPLICATE_ID、INVALID_AMOUNT 各一条。净差异和绝对差异分别为 (10,10)、(0,0)、(0,0)。
- T-010、T-011：按第 6 节三个完整样例逐键比较，故障发生前的差异不得残留。对 T-008 另核验重复调用的 issues 顺序。
- T-014：按第 7 节验收性能。A 超限且 B 非列表时 INVALID_INPUT_B，双超限时 LIMIT_EXCEEDED_A；各侧单独传入元组或超限列表时分别对应第 5.2 节该侧错误。
- T-015：A[1] 的三个缺字段错误按 order_id、amount、status 排列。另将 A 改为单条空 ID、负金额、未知状态的字典，B 空。三类非法问题各 1，无法识别记录 1，异常订单 0，完整性 false。
- T-017：以 A 单条 K1:0、B 同值为基线，每次仅改 A 一个值。ID 取前空白、后空白、空串、整数 1 或 None 时各报 INVALID_ID 和 B 侧订单在 A 缺失，异常订单 1、无合法 ID 记录 1。金额取 −1、1.0、"1"、True、False、None 各仅报 INVALID_AMOUNT；状态取「已支付」「已付款 」或 None 各仅报 INVALID_STATUS。后两组隔离 K1，不报缺失。

## 9. 新增技术验收与追踪

M01–M07 属 CR-001，U01–U05 属 CR-002，X01–X03 联合验收。默认单项为 K1、金额 1、已付款，双侧同值，单条索引 0。批量编号同第 7 节。每项均按第 3–6 节逐键比较精确类型、证据与顺序，未列问题计数均 0，结果独立，输入不变。

|测试|验收|需求|场景|输入|预期|
|---|---|---|---|---|---|
| T-018 | AC-018 | REQ-013、REQ-007 | M01 | 双方同值，分别 0、M−1、M | PASS，纳入 1，双方总额为该值，双差 0，完整 |
| T-019 | AC-019 | REQ-013、REQ-007 | M02 | A 为 M+1，B 为 M，再交换侧 | 仅越界侧 INVALID_AMOUNT，异常订单 1，双侧排除，纳入与金额均 0，完整性假 |
| T-020 | AC-020 | REQ-013、REQ-007 | M03 | 双方均为 K1、K2，各笔 5×10**4299 | ISSUES，4 个金额问题、2 个异常 ID，各排除 2，零汇总，不回显，默认 JSON 成功 |
| T-021 | AC-021 | REQ-013、REQ-007 | M04 | 两端各 10000 个相同唯一 ID，均 M | PASS，纳入 10000，各总额 10¹⁵，双差 0 |
| T-022 | AC-022 | REQ-013、REQ-007 | M05 | 两端各 10000 个完全不相交 ID，均 M | ISSUES，纳入及缺失各 20000，净 0，绝对差 2×10¹⁵，完整 |
| T-023 | AC-023 | REQ-013、REQ-007 | M06 | 一端 10000 笔 M，另一端空，交换 | 净 ±10¹⁵，绝对差 10¹⁵，仅缺失 10000，完整 |
| T-024 | AC-024 | REQ-013、REQ-007 | M07 | A 同 ID 两条 M、M+1，B 一条 M | 一个重复和一个金额问题，异常 ID 1，三条隔离，不报缺失 |
| T-025 | AC-025 | REQ-014、REQ-002 | U01 | 两端乱序对应中文、英文、01、1、A、a、Emoji、预组 é 和分解序列 | PASS，按不同码点序列分别纳入，逐项数量一致 |
| T-026 | AC-026 | REQ-014、REQ-002 | U02 | 单条 ID 各含 D800、DBFF、DC00、DFFF，含单独及夹在文字中，另一端空，交换来源 | 仅 INVALID_ID，位置正确，不回显，异常订单 0、无合法 ID 1、纳入 0、完整性假 |
| T-027 | AC-027 | REQ-014、REQ-002 | U03 | A 为 D83D 和 DE00 两码点串，B 为单个 U+1F600，金额 7 | INVALID_ID 和 A 缺失各 1，B 纳入，净 −7，绝对差 7，无隔离，完整性假 |
| T-028 | AC-028 | REQ-014、REQ-002 | U04 | A 同时含该代理串和合法 Emoji，B 同一合法 Emoji | 合法一对匹配，仅 1 个无效 ID，无重复或缺失，纳入 1 |
| T-029 | AC-029 | REQ-014、REQ-002 | U05 | U+D7FF、U+E000、U+10000、U+10FFFF 分别合法配对 | 四个独立合法 ID，不误伤边界 |
| T-030 | AC-030 | REQ-013、REQ-014、REQ-008 | X01 | 同条含代理、M+1、非法状态 | 三项字段问题，无合法 ID 记录只计 1，无猜配，不泄露原始值 |
| T-031 | AC-031 | REQ-015、REQ-010 | X02 | M04–06、U01–05，另加整体 ERROR | 两条 JSON 路径保持类型、键、值、列表顺序、版本和三态结构 |
| T-032 | AC-032 | REQ-013、REQ-014、REQ-015、REQ-011、REQ-012 | X03 | 整数及字符串重载子类、69 项分版回归、三组标准满载场景 | 投影规则保持，原覆盖保留，性能各预热 1 次正式 5 次，每组最大 ≤5 秒 |

### 9.1 确定性断言

- M02、M03、M07 为 ISSUES，complete=false，纳入 0，四项金额及无法识别记录均 0。M02 双侧各排除 1；M03 两侧索引 0、1 分别报错，隔离 K1、K2；M07 重复索引 [0,1]，越界 A[1]，异常订单 1，不生成缺失。M05 两侧各缺 10000，M06 先 A 满后 B 满，缺失侧分别 B、A。M05、M06 异常订单数等于缺失数。
- U01 用 中、abc、01、1、A、a、U+1F600、U+00E9、U+0065 后接 U+0301 共 9 个 ID，B 逆序。U05 同样逆序。分别纳入 9、4，各侧金额等于纳入数。U02 每个代理单独及置于 x 和 y 之间分别执行。U03、U04 的非法串由两个代理码点直接构造，不预先 JSON 解码。U03 缺失证据 B[0]，异常订单及无法识别记录各 1。U04 合法 A[1] 配 B[0]，异常订单 0。U02–04 均 ISSUES、不完整、仅排除非法记录，H 为空。
- X01 取 A[0] 单个 U+D800、M+1、状态 X，B 空。INVALID_ID、INVALID_AMOUNT、INVALID_STATUS 各 1，均定位 A[0] 且 order_id 为 null，异常订单及纳入均 0，H 为空，金额全零，不完整。
- X02 另用 A 非列表、B 空触发 INVALID_INPUT_A。对结果分别运行默认 json.dumps/loads 及 ensure_ascii=False 后严格 UTF-8 编码、解码再 loads。递归检查键集、精确类型、值、列表顺序、整数安全界和全部字符串无代理。对 U01、U05 另测 B 空和 A 每个 ID 重复一次且 B 保持合法配对，分别使 ID 进入缺失明细与隔离数组。按原始码点元组检查唯一数 9 或 4、顺序及位置；合法补充字符在默认编码出现代理转义仍须解码为单个标量。M03 验证结果可序列化，禁止依赖序列化原始超限输入。
- X03 以安全上限对 0 和 M+1 对 0 验证整数子类，覆盖不可哈希及重载字符串、输入附加属性独立性。单笔 M+1 对 0 仍返回差 M+1、matched=false。旧测试迁移按 PLAN，第 7 节性能三组额外逐次核验精确契约，验证在计时外。
- Python 往返和安全界为必验。本机已有 Node.js 时可补测 JSON.parse、Number.isSafeInteger、极值及 Array.from 按码点复核身份。缺失不得安装，未执行记录为未验证，不据 Python 结果宣称跨端实测。
