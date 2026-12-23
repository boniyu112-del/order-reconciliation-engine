# Order Reconciliation Engine V1.1 MCP 阶段验收报告

本阶段验证本地开发环境下的工具集成。对应 Git Commit 为 `2fd0eb6`。本报告汇总项目负责人提供的既有验收记录及会话中的真实工具返回，文档收尾期间未重跑测试或真实接口。历史[核心验收报告](v1.1/V11_FINAL_ACCEPTANCE_REPORT.md)保留原有范围。

## 自动化测试与持续集成

| 范围 | 既有验收结果 |
| --- | --- |
| Windows 本地全量 | 117 项通过，退出码 0 |
| MCP 专项 | 13 项通过，已计入全量，其中服务及历史查询 9 项、计算 4 项 |
| Linux Docker 全量 | 117 项通过，耗时 2.537 秒，退出码 0 |
| GitHub Actions 工作流 #11 | 成功，耗时 40 秒，具体云端测试数量待日志核对 |

原始 V1.1 核心 81 项，加上 API 和数据库扩展 23 项，形成此前的 104 项基线。加入 MCP 专项 13 项后共 117 项。Windows 和 Linux Docker 分别执行同一规模的套件，数量不累加。

## MCP 三工具端到端验收

既有 MCP Client 端到端测试通过，覆盖 STDIO 服务的 `get_server_info`、`calculate_reconciliation` 和 `get_reconciliation_history`。以下另列 Codex Agent 实际调用证据。

## Codex Agent 真实工具调用

三个调用均通过，MCP 外层均返回 `isError=false`。订单为模拟数据。

| 调用 | 返回摘要 |
| --- | --- |
| `get_server_info` | Order Reconciliation Engine，版本 1.1，模式 read-only，状态 ready |
| `calculate_reconciliation` | 实时内存对账，订单 ORDER-AI-001，完整返回结果，无需写库 |
| `get_reconciliation_history` | 本地真实接口只读查询一次，返回 success，record_id 和 data.id 均为 11，订单 DOCKER-INTEGRATION-001 |

| 场景 | A 方金额 | B 方金额 | 净差额 | 绝对差额 | 业务状态 |
| --- | ---: | ---: | ---: | ---: | --- |
| 实时对账 | 100 | 85 | 15 | 15 | ISSUES |
| 历史记录 ID 11 | 100 | 90 | 10 | 10 | ISSUES |

两个结果均为 `complete=true`、`error=null`，双方状态均为已付款，各有一项金额不一致（`AMOUNT_MISMATCH`）。两次调用对应不同订单。历史查询返回已有结果，未将实时计算结果保存为记录 11。

## 验收边界与发布决定

- 基础敏感信息检查通过，覆盖范围有限，不能代替完整安全审计。
- 历史查询成功证明工具返回了目标记录。返回字段未单独证实底层端口、认证过程或 PostgreSQL 连接链路。
- 云端测试数量须从工作流日志独立确认。本地复核步骤见 [MCP 使用指南](MCP_GUIDE.md)。
- 历史独立评审结论保留为 CONDITIONAL PASS。**尚未批准生产部署。**
