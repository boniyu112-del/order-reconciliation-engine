# Order Reconciliation Engine V1.1 开发任务

依据 [PLAN](PLAN.md) 和 [SPEC](SPEC.md)。任务编号独立于 V1.0。下列文件范围只在未来逐项授权后有效。任务卡状态及验证记录另需授权更新。串行执行，依赖未完成不得启动。状态由 PENDING 到 IN_PROGRESS，实际关卡满足才 COMPLETED，阻塞或验收失败记 BLOCKED 或 FAILED 并暂停。预定红灯仅用于证明测试能捕获旧行为，不算产品通过。按任务保留命令、退出码、环境、失败原因、证据与哈希。禁止删测、放宽门槛、改历史文档或跳过未通过的依赖。

## V11-TASK-001 保存可恢复基线

- 对应申请：CR-001、CR-002
- 前置依赖：无
- 允许修改的文件：仅未来授权的本地独立归档，不改工作树
- 实施目标：保存PLAN 第 2 节清单、原始字节和历史证据
- 新增测试与验收标准：重算每项 SHA-256，在隔离目录恢复并比对，复跑旧套件
- 兼容性影响：保留 69 方法、203 子用例及旧版本输出
- 完成条件：恢复可读、无差异、旧版回归通过
- 状态：COMPLETED
- 验证记录：2026-12-23 Windows 11 build 26300，Python 3.13.14。snapshots/v1.0 独立恢复 12 文件逐字节哈希通过，见 BASELINE.md、SHA256SUMS。工作树及独立归档均 69 方法、203 子用例成功，退出 0。R-03、R-04 旧风险重现。

## V11-TASK-002 新增金额测试

- 对应申请：CR-001
- 前置依赖：V11-TASK-001
- 允许修改的文件：tests/test_orders.py
- 实施目标：建立 M01–M07 及整数子类的分版预期
- 新增测试与验收标准：T-018–024，先确认 M02、M03、M07 触发旧版业务断言失败；M01、M04–06 为通过对照
- 兼容性影响：不以版本字符串差异代替金额失败
- 完成条件：记录红灯输入和对照，原测试无新增非预期失败
- 状态：COMPLETED
- 验证记录：-B -m unittest discover -s tests -v，74 方法退出 1。仅 M02 两方向、M03、M07 共 4 个预期断言失败，M01、M04–06 和原 69 项通过，无错误。

## V11-TASK-003 新增标量测试

- 对应申请：CR-002
- 前置依赖：V11-TASK-002
- 允许修改的文件：tests/test_orders.py
- 实施目标：构造原生代理串、合法补充字符及 X01 多错
- 新增测试与验收标准：T-025–030，U02–04 和 X01 暴露旧逻辑，U01、U05 为合法对照
- 兼容性影响：保留既有字符串投影及组合字符断言
- 完成条件：核实失败来自身份或分类，记录原索引
- 状态：COMPLETED
- 验证记录：同一全量命令运行 79 方法退出 1，新增 U02 16、U03、U04、X01 各 1 个断言失败，含金额共 23 个预期失败。U01、U05 对照及旧 69 方法通过，0 错误。

## V11-TASK-004 实施金额范围

- 对应申请：CR-001
- 前置依赖：V11-TASK-003
- 允许修改的文件：src/reconciliation.py
- 实施目标：在原生投影后判断 0 至 M，沿用隔离及判重
- 新增测试与验收标准：M01–07 的业务断言通过，补核 M+1 单笔及布尔拒绝
- 兼容性影响：旧 10**50 批量合法预期暂冲突，单笔无上限
- 完成条件：除明确登记的过渡差异及待实现标量测试外无回归
- 状态：COMPLETED
- 验证记录：全量 79 方法退出 1，M01–07 全通过，仅标量待实施 19 个及已批准 10**50 旧预期 1 个失败。-B -S -c 单笔 M+1 和布尔拒绝退出 0。

## V11-TASK-005 实施标量判定

- 对应申请：CR-002
- 前置依赖：V11-TASK-004
- 允许修改的文件：src/reconciliation.py
- 实施目标：索引前拒绝任意代理，保留合法码点和脱敏定位
- 新增测试与验收标准：U01–05、X01 业务断言通过，复核 M07、T-009、T-017
- 兼容性影响：不清洗、不限长，无合法 ID 不隔离对端
- 完成条件：金额和标量新业务断言均通过，无新异常差异
- 状态：COMPLETED
- 验证记录：全量 79 方法退出 1，U01–05、X01 及全部 M 通过，仅已登记的 TrickyInt(10**50) 旧预期失败。

## V11-TASK-006 切换三态版本

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-005
- 允许修改的文件：src/reconciliation.py
- 实施目标：同步正常、预检和系统失败输出及接口说明
- 新增测试与验收标准：分别构造 PASS、ISSUES、两种 ERROR 路径，核验七键和字符串 1.1
- 兼容性影响：固定接受 1.0 的消费者需迁移
- 完成条件：三态版本一致，差异清单只含已知旧预期
- 状态：COMPLETED
- 验证记录：全量 79 方法退出 1，仅 35 个版本预期及 1 个旧金额失败。-B -S -c 探针打印中文因 cp1252 退出 1，改 -X utf8 重跑退出 0，PASS、ISSUES、INVALID_INPUT_A 和 EXECUTION_FAILED 四路均七键且版本 1.1。

## V11-TASK-007 迁移分版预期

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-006
- 允许修改的文件：tests/test_orders.py、tests/benchmark_orders.py
- 实施目标：执行PLAN 第 3 节测试迁移清单，新增 X02、X03 对照
- 新增测试与验收标准：逐键检查三态样例和性能验证器，错键、False 替代 0、证据错序须被拒绝
- 兼容性影响：保留旧版归档和子类测试强度
- 完成条件：过渡差异清零，全部旧测试意图可追踪，新正式套件通过
- 状态：COMPLETED
- 验证记录：CR-001 将 NativeFieldTests.test_native_integer_before_validation_comparison_and_arithmetic 的 10**50 对 0 从合法差异改为隔离和零汇总，补 M 和 M+1。两案共同将 PublicTests._call、test_failure_after_differences_then_recovery、ContractTests 引用的三份共享 JSON 样例、test_rejections_stop_before_scan、性能 verify 的固定 1.0 改 1.1。新增 X02/X03。全量 81 方法退出 0。-B -S -c 验证器三组有效对照通过且拒绝 41 个错误结果，退出 0。

## V11-TASK-008 回归未变功能

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-007
- 允许修改的文件：无，仅读取源码及正式测试
- 实施目标：执行 T-001–017 和分版全量回归
- 新增测试与验收标准：单独验证原单笔测试；复核容量优先级、故障清理、排序、进程离线与不同哈希种子
- 兼容性影响：单笔签名、四字段、异常次序及消息完全保持
- 完成条件：69 项逐方法有结果，原 203 子用例逐项映射，差异仅限批准项
- 状态：COMPLETED
- 验证记录：全量 discover -v 81 OK（1.227 秒），原 69 方法逐名保留。-B -S -c addSubTest 统计 231 成功，无跳过或错误，原 203 仅迁移 10**50 预期，新增 26+2。单独 -p test_reconciliation.py 3/3。进程审计网络、HTTP、DNS、SQLite 命中 0，种子 13/71 各 81 OK，嵌套 17/953，C 输入不变，结果摘要 b72bd429e5c96623ec29a9a22b29e2f2ffc1db05217f31e0529bf8dd7503123a。均退出 0。非系统断网。T-014 性能另验。

## V11-TASK-009 验收新增场景

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-008
- 允许修改的文件：无，仅执行离线验证
- 实施目标：执行 T-018–032 的全部功能部分，汇总 15 行证据
- 新增测试与验收标准：逐项复算 M、U、X，核对安全整数和 Python 双路径；按条件补测 Node.js
- 兼容性影响：不得把可选验证记作已通过
- 完成条件：必验功能全部通过，X03 性能子项明确待下一步
- 状态：COMPLETED
- 验证记录：-B -S -c 追加精确整数类型核验，BatchBoundaryTests 12/12 退出 0。M01–07、U01–05、X01–03 功能通过。原 R-03 现 ISSUES、4 个 INVALID_AMOUNT、总额 0，可序列化；原 R-04 仅合法标量保留，MISSING_ORDER 和 INVALID_ID 各 1，默认及严格 UTF-8 往返一致。安全界与输入独立性通过。Get-Command node 初查退出 1，PATH 与两个常规路径未找到，JavaScript 未验证，未安装。X03 性能待 010。

## V11-TASK-010 正式性能复测

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-009
- 允许修改的文件：无，仅执行现有工具
- 实施目标：完成 T-014 和 X03 的正式性能部分
- 新增测试与验收标准：按 SPEC 第 7 节三组各预热 1 次、实测 5 次，逐次核验并保留全部样本
- 兼容性影响：保持原场景、计时边界和最大值门槛
- 完成条件：每组最大值 ≤5 秒，15 次业务校验通过，补齐 X03
- 状态：COMPLETED
- 验证记录：-B -S -m tests.benchmark_orders 退出 0。三组各预热一次、实测五次，全部 verified。最大值依次 0.038192100、0.073772400、0.083076200 秒，均不超过 5 秒。无并行测试，未保证整机独占。

### 001–010 执行证据 · 2026-12-23

以下为实施方实测，未执行独立评审或正式回滚。项目根目录下使用 .venv，-B 禁止生成字节码。正式命令如下。

~~~powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_reconciliation.py -v
.\.venv\Scripts\python.exe -B -S -m tests.benchmark_orders
~~~

归档根目录以项目解释器 -B -S -c 发现 tests，核验四个导入路径并通过 addSubTest 计数。临时实验同样使用 -B -S -c。旧版 RED、过渡差异和诊断命令退出码见任务卡。当前 81 个方法、231 个子用例通过，0 跳过。测试迁移仅涉及原 10**50 假设及固定版本值，性能工具仅更改版本常量。下表列主要证据，编号覆盖不代表代码行覆盖。T-011 另含二次调用及排序，T-017 另含严格 ID 配对。T-014、T-032 的性能子项已由 010 补齐。

|需求|验收|测试|通过证据|
|---|---|---|---|
|REQ-001、REQ-007、REQ-008、REQ-009|AC-001|T-001|test_balanced_and_empty|
|REQ-002、REQ-009|AC-002|T-002|test_field_errors_and_strict_ids|
|REQ-003|AC-003|T-003|test_repeat_and_reverse|
|REQ-004|AC-004|T-004|test_complete_missing_order_evidence|
|REQ-005、REQ-007、REQ-008|AC-005|T-005|test_comparison_cases|
|REQ-006|AC-006|T-006|test_comparison_cases|
|REQ-007|AC-007|T-007|test_signed_and_cancelling_differences|
|REQ-005、REQ-006、REQ-008|AC-008|T-008|test_comparison_cases|
|REQ-002、REQ-003、REQ-004、REQ-007、REQ-008|AC-009|T-009|test_t009_scope|
|REQ-009、REQ-010|AC-010|T-010|test_failure_after_differences_then_recovery|
|REQ-010、REQ-001|AC-011|T-011|test_frozen_examples|
|REQ-011|AC-012|T-012|test_public_signature|
|REQ-012|AC-013|T-013|test_two_hash_seeds + 008 进程审计|
|REQ-001、REQ-009、REQ-012|AC-014|T-014|test_accepted_sizes_and_exact_business_results + 010|
|REQ-002、REQ-008、REQ-009|AC-015|T-015|test_t015_missing_field_order|
|REQ-002、REQ-003、REQ-007、REQ-008|AC-016|T-016|test_t016_overlap_excludes_each_position_once|
|REQ-001、REQ-002、REQ-007|AC-017|T-017|test_t017_zero_amount_paired_boundaries|
|REQ-013、REQ-007|AC-018|T-018|test_m01_valid_limits|
|REQ-013、REQ-007|AC-019|T-019|test_m02_excess_on_either_side|
|REQ-013、REQ-007|AC-020|T-020|test_m03_overflowing_sum|
|REQ-013、REQ-007|AC-021|T-021|test_m04_m05_m06_maximum_batches|
|REQ-013、REQ-007|AC-022|T-022|test_m04_m05_m06_maximum_batches|
|REQ-013、REQ-007|AC-023|T-023|test_m04_m05_m06_maximum_batches|
|REQ-013、REQ-007|AC-024|T-024|test_m07_duplicate_and_excess|
|REQ-014、REQ-002|AC-025|T-025|test_u01_u05_distinct_scalar_sequences|
|REQ-014、REQ-002|AC-026|T-026|test_u02_surrogates|
|REQ-014、REQ-002|AC-027|T-027|test_u03_pair_is_not_a_scalar|
|REQ-014、REQ-002|AC-028|T-028|test_u04_no_false_duplicate|
|REQ-014、REQ-002|AC-029|T-029|test_u01_u05_distinct_scalar_sequences|
|REQ-013、REQ-014、REQ-008|AC-030|T-030|test_x01_combined_invalid_fields|
|REQ-015、REQ-010|AC-031|T-031|test_x02_error_transport|
|REQ-013、REQ-014、REQ-015、REQ-011、REQ-012|AC-032|T-032|test_x03_single_amount_has_no_batch_limit + NativeFieldTests、010|

### 正式性能终端输出（秒）

~~~text
{"os": "Windows 10.0 build 26300", "python": "3.13.14", "cpu": "13th Gen Intel(R) Core(TM) i7-1355U", "logical_cpus": 12, "physical_bytes": 16849256448}
A warmup OK ('PASS', 10000, 0, 0, 0, 10000)
A 1 0.036366800 verified
A 2 0.038192100 verified
A 3 0.037323400 verified
A 4 0.034990000 verified
A 5 0.034959900 verified
A {"min": 0.03495989996008575, "median": 0.036366800079122186, "mean": 0.03636644002981484, "max": 0.038192100008018315}
B warmup OK ('ISSUES', 20000, 20000, 0, 20000, 10000)
B 1 0.066486400 verified
B 2 0.067766000 verified
B 3 0.073772400 verified
B 4 0.066938200 verified
B 5 0.067406000 verified
B {"min": 0.06648639997001737, "median": 0.06740600010380149, "mean": 0.06847380001563579, "max": 0.07377240003552288}
C warmup OK ('ISSUES', 10000, 20000, -10000, 10000, 20000)
C 1 0.062400700 verified
C 2 0.076063400 verified
C 3 0.083076200 verified
C 4 0.065388600 verified
C 5 0.070926500 verified
C {"min": 0.06240070005878806, "median": 0.07092650001868606, "mean": 0.07157108001410961, "max": 0.0830761999823153}
~~~

### SHA-256 核对

原有文件与新增归档如下，未变化项列一份摘要。本文自身的最终哈希在外部交付报告中列出，避免自引用。

|文件|执行前|交付|
|---|---|---|
|AGENTS.md|a92384aa23cf193901bb95a6f778a905e146a8d82c55c9bf12306bf204b377c3|与执行前相同|
|docs/CHANGE_REQUEST.md|ed0eeb9869488df3046360275992e1abb7e4bb53e23b6e457fe90301c5ac8c21|与执行前相同|
|docs/CONTEXT_ENGINEERING.md|e547fbce53b4c67df26a9bf1af1e0798dd0a74c7b85ae7901ce78de7cc6b9b55|与执行前相同|
|docs/PLAN.md|d32693f921a7fd22af2ea43a49bd7f0b1e571baff461f8a768b9e249c587e716|与执行前相同|
|docs/PRD.md|c8f4b2ea05fdf203292796b89aa8a38af9586bb822632530ff2715568354c326|与执行前相同|
|docs/REVIEW.md|2b0ea88c33788c5a9e2616e3a0f41c758d20e4b4c480c3864c4ac384224e7881|与执行前相同|
|docs/REVIEW_FIXES.md|61abaa7a43756ac329ff388434d0b0e033769e888c283faca13fded89ea200f9|与执行前相同|
|docs/RE_REVIEW.md|f24ef71c4762d3fda821499cc61800b5d9a509cb8762327e6b932919a1b18204|与执行前相同|
|docs/SPEC.md|df64197534e1b673141ed339267916b3466c8bf236403a51345b8f2fadc3215f|与执行前相同|
|docs/TASKS.md|1eab2faf3987c3ee2b7e553f99f61a1f076548f63f11dea3502151083f721c9f|与执行前相同|
|src/reconciliation.py|fcfe865cb73fdca01b1545287bb40da1538d0da81bd2738f2c2d90a088d72c94|523d4e60b7a254eee4ebf3990f1213bb84c33525496a13293950ebc047c5a840|
|tests/benchmark_orders.py|19857690791c298d89051e1a0ad9ff700085d4c87a066a943aab08d846201a4e|0740b6e317546c6d5445fb1493f9fc616c71d639b7ad416e6d2a1ad349a16e0e|
|tests/test_orders.py|e839b16fb089e6c1fb782a0645a5f5220cbfce0863f64302ccbe7de32c89b1a1|8ffb68df4d1a2999f9e32cdda6ddb2d4137a9ad1be658d75129aa4e86f958edd|
|tests/test_reconciliation.py|3b78fca72ffcdbe7f4e97f9d551e3f139903187b5ee015e5bc8e59f4bdee7fb4|与执行前相同|
|snapshots/v1.0/BASELINE.md|新增|c8be36033b786713f5735c5a6e825ed9714fe6b1ce9076fc420ade4efb40ddb3|
|snapshots/v1.0/SHA256SUMS|新增|21e1462db6b31c2f64d46824937a405655c74e5fa649946bcf9b8ac17c90d7ae|
|snapshots/v1.0/docs/CHANGE_REQUEST.md|新增|ed0eeb9869488df3046360275992e1abb7e4bb53e23b6e457fe90301c5ac8c21|
|snapshots/v1.0/docs/PLAN.md|新增|d32693f921a7fd22af2ea43a49bd7f0b1e571baff461f8a768b9e249c587e716|
|snapshots/v1.0/docs/PRD.md|新增|c8f4b2ea05fdf203292796b89aa8a38af9586bb822632530ff2715568354c326|
|snapshots/v1.0/docs/REVIEW.md|新增|2b0ea88c33788c5a9e2616e3a0f41c758d20e4b4c480c3864c4ac384224e7881|
|snapshots/v1.0/docs/REVIEW_FIXES.md|新增|61abaa7a43756ac329ff388434d0b0e033769e888c283faca13fded89ea200f9|
|snapshots/v1.0/docs/RE_REVIEW.md|新增|f24ef71c4762d3fda821499cc61800b5d9a509cb8762327e6b932919a1b18204|
|snapshots/v1.0/docs/SPEC.md|新增|df64197534e1b673141ed339267916b3466c8bf236403a51345b8f2fadc3215f|
|snapshots/v1.0/docs/TASKS.md|新增|1eab2faf3987c3ee2b7e553f99f61a1f076548f63f11dea3502151083f721c9f|
|snapshots/v1.0/src/reconciliation.py|新增|fcfe865cb73fdca01b1545287bb40da1538d0da81bd2738f2c2d90a088d72c94|
|snapshots/v1.0/tests/benchmark_orders.py|新增|19857690791c298d89051e1a0ad9ff700085d4c87a066a943aab08d846201a4e|
|snapshots/v1.0/tests/test_orders.py|新增|e839b16fb089e6c1fb782a0645a5f5220cbfce0863f64302ccbe7de32c89b1a1|
|snapshots/v1.0/tests/test_reconciliation.py|新增|3b78fca72ffcdbe7f4e97f9d551e3f139903187b5ee015e5bc8e59f4bdee7fb4|
|experiments/context_scope/AGENTS.md|90ccb254a5fccb92027b06e7e8e8a02c85e47401cd504fc73766d52903d20f1c|与执行前相同|
|experiments/context_scope/child/AGENTS.md|843b9ac9405c028b05d95b7c97f8fe137952c2cabd7db24387bb1d62fd556b10|与执行前相同|
|experiments/context_scope/child/docs/CONTEXT_ENGINEERING.md|e547fbce53b4c67df26a9bf1af1e0798dd0a74c7b85ae7901ce78de7cc6b9b55|与执行前相同|
|docs/v1.1/PLAN.md|c62723817e36a59a7639a6ab0ac1f434c716155626fe95da14a0b288af975bf0|与执行前相同|
|docs/v1.1/PRD.md|296faa6d604ce4f1d5e3da8f165dcd616c3a554294aadda22262ccfc70584fdf|与执行前相同|
|docs/v1.1/SPEC.md|7f29100acdd85db6e0e7db202a6e0e591f4dca209e4ad3863dd6ef357fa31fec|与执行前相同|
|docs/v1.1/TASKS.md|8d23fd56ccfbcf3704d5f9fa3b83272a36df59cae4804b829e36cc2a1a61ba60|见交付报告|

## V11-TASK-011 独立代码评审

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-010
- 允许修改的文件：仅后续授权的独立评审记录，不改实现
- 实施目标：提交版本差异、历史风险、覆盖矩阵及实测证据供独立复核
- 新增测试与验收标准：独立重放 R-03、R-04、五项原修复及回归、性能证据
- 兼容性影响：不覆盖三份历史报告，不预判缺陷关闭
- 完成条件：独立结论与剩余风险有记录，阻塞项解决并复核后才继续
- 状态：PENDING

## V11-TASK-012 验证回滚

- 对应申请：CR-001、CR-002
- 前置依赖：V11-TASK-011
- 允许修改的文件：仅后续授权的隔离恢复区及演练记录
- 实施目标：按 PLAN 在隔离区恢复旧工件并演练停止切换
- 新增测试与验收标准：逐文件比对哈希，复测旧 69 方法及 1.0 三态，核对批次去重和停用分支
- 兼容性影响：不得混版改标或覆盖当前工作树
- 完成条件：可恢复、可停止、无重复入账，演练证据可复核
- 状态：PENDING
