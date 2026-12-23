# Order Reconciliation Engine V1.1 MCP 使用指南

## 工作方式

项目使用 Python 包 `mcp` 2.4.0（Model Context Protocol SDK）。2.4.0 是 SDK 版本，工具报告的 1.1 是对账引擎版本。

Codex Agent 选择工具并提供参数。MCP Client 启动本地 Server 子进程，通过标准输入发送协议消息，从标准输出读取响应。Server 调用 `run_stdio_async()`，标准输出仅用于协议，诊断信息应发往标准错误并脱敏。STDIO 本身无需监听端口。

| 工具 | 参数 | 结果和依赖 |
| --- | --- | --- |
| `get_server_info` | `{}` | 返回名称、版本、模式和状态。可用于检查服务注册 |
| `calculate_reconciliation` | `orders_a`、`orders_b` 两个数组 | 调用本地 `reconcile_orders`，返回汇总和异常明细，不保存订单 |
| `get_reconciliation_history` | `record_id` 为正整数，不接受布尔值 | 通过本机 FastAPI 查询已有记录，读取 `data.result_data` |

只有历史查询依赖本地 API 和 PostgreSQL。服务访问 `http://127.0.0.1:18000/reconcile/history/{record_id}`，请求超时配置为 10 秒。由服务内部优先使用已有环境变量 `RECONCILIATION_API_KEY`，再按实现查找项目根目录的 `.env`。不要查看、粘贴或记录密钥，也不要把密钥放进启动参数或项目配置。

## 启动与 Codex 配置

在项目根目录使用已准备好的 Python 3.13 虚拟环境，需包含 `mcp` 2.4.0、`httpx` 和项目依赖。手动检查入口可运行以下 PowerShell 命令。

```powershell
.\.venv\Scripts\python.exe -B -m mcp_server.history_candidate
```

进程等待客户端输入是正常现象。按 Ctrl+C 结束手动检查。正常使用时由客户端启动进程，无需另开一个实例。

以下为项目级 `.codex/config.toml` 示例。将两处示例路径替换为同一项目的实际路径。已有同名配置时避免重复定义。

```toml
[mcp_servers.order_reconciliation]
command = 'C:\projects\order-reconciliation-engine\.venv\Scripts\python.exe'
args = ["-B", "-m", "mcp_server.history_candidate"]
cwd = 'C:\projects\order-reconciliation-engine'
```

项目级配置会启动本地程序。先核对仓库来源、解释器和启动模块，仅在确认可信后信任该项目。未受信任时项目配置可能被忽略。重新打开项目或启动新会话，检查客户端能否列出表中三个工具。项目受信任后仍须按任务授权范围调用工具。

## 分层验证

### 自动化回归

在已配置依赖的项目根目录执行。第一条只运行 MCP 专项，第二条包含专项在内的全量测试。

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_mcp*.py" -v
$LASTEXITCODE
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
$LASTEXITCODE
```

V1.1 基线分别为 13 项和 117 项，检查输出中的测试数、OK 和退出码 0。历史查询的模拟测试不能证明真实数据库可达。

### MCP Client 与 Codex Agent 验收

客户端建立 STDIO 会话并初始化，调用 `tools/list` 核对名称，再通过 `tools/call` 逐个传入下表参数。在 Codex 中可要求 Agent 直接调用相同工具并展示实际返回。记录工具名、脱敏参数、`isError` 和业务结果，工具不可用时停止，不用本地计算替代。

| 工具 | JSON 参数 | 核对字段 |
| --- | --- | --- |
| `get_server_info` | `{}` | `status=ready`、`mode=read-only` |
| `calculate_reconciliation` | `{"orders_a":[{"order_id":"ORDER-AI-001","amount":100,"status":"已付款"}],"orders_b":[{"order_id":"ORDER-AI-001","amount":85,"status":"已付款"}]}` | `summary.net_difference=15`、`issues[0].code=AMOUNT_MISMATCH` |
| `get_reconciliation_history` | `{"record_id":11}` | 外层 `status=success`，原验收数据的 `data.result_data.summary.net_difference=10` |

第三步仅在另获本地真实查询授权、[本地服务](DEPLOYMENT.md)就绪且已有对应模拟记录时执行。记录可能随环境变化，缺失时报告实际结果，不创建或覆盖数据。工具成功与业务一致性分别判断，`ISSUES` 表示发现对账异常。

## 故障排查

| 现象 | 检查方法 |
| --- | --- |
| 没有工具或只出现一个工具 | 核对项目是否受信任、配置层级和工作目录，确认入口为 `mcp_server.history_candidate`，重新建立会话 |
| 模块导入失败 | 检查解释器是否来自本项目虚拟环境，核对 SDK 版本和依赖，未经授权不安装包 |
| STDIO 初始化失败 | 检查进程是否提前退出、标准输出是否混入普通日志，仅查看脱敏诊断 |
| 查询失败 | 先检查正整数 ID。认证失败时由维护者核对服务端凭证配置，记录不存在时核对数据环境 |
| 连接超时或数据库不可用 | 分别检查本地 18000 端口对应的 API 和 PostgreSQL 服务状态，勿切换到外部接口 |

参见 [MCP 阶段验收报告](MCP_ACCEPTANCE_REPORT.md)。
