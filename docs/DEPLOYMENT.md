# Order Reconciliation Engine V1.1 部署指南

## 一、项目简介

本项目是基于 Python 的订单对账系统。
使用 FastAPI 提供 HTTP 接口，PostgreSQL 保存对账记录，Docker Compose 管理容器。

当前状态：本地 Docker 部署验收通过，尚未批准公网生产部署。

## 二、运行环境

- Python 3.13
- Docker Desktop
- Docker Compose
- Windows PowerShell
- PostgreSQL 17

## 三、项目下载

git clone https://github.com/boniyu112-del/order-reconciliation-engine.git
cd order-reconciliation-engine

## 四、环境变量

在项目根目录创建 .env 文件，配置以下变量：

- POSTGRES_USER：数据库用户名
- POSTGRES_PASSWORD：数据库密码
- POSTGRES_DB：数据库名称
- RECONCILIATION_API_KEY：API 身份认证密钥

严禁将 .env、真实密码或 API Key 提交至 GitHub。

## 五、启动数据库

docker compose up -d db
docker compose ps db

等待 PostgreSQL 显示 healthy。

## 六、构建 API

docker compose -f compose.yaml -f compose.api.candidate.yaml build reconciliation-api

## 七、启动 API

docker compose -f compose.yaml -f compose.api.candidate.yaml up -d --no-deps reconciliation-api

本地 API 地址：http://127.0.0.1:18000

## 八、健康检查

Invoke-RestMethod http://127.0.0.1:18000/health

预期结果：HTTP 200。

## 九、API 接口

| 方法 | 接口 | 认证要求 |
|---|---|---|
| GET | /health | 无 |
| POST | /reconcile | API Key |
| POST | /reconcile/save | API Key |
| GET | /reconcile/history/{record_id} | API Key |

受保护接口必须携带 X-API-Key 请求头。

## 十、数据库持久化

对账结果通过 /reconcile/save 写入 PostgreSQL。
历史记录通过 /reconcile/history/{record_id} 查询。
已验证 API 重启后可以读取原有历史记录。

## 十一、安全配置

- API 容器使用非 root 用户 appuser。
- API 根文件系统设置为只读。
- 临时目录使用 tmpfs。
- API 和数据库端口仅绑定本机。
- API 使用密钥认证。
- Docker 构建排除备份文件。

## 十二、重启与日志

仅重启 API：

docker compose -f compose.yaml -f compose.api.candidate.yaml restart reconciliation-api

查看 API 日志：

docker compose -f compose.yaml -f compose.api.candidate.yaml logs --tail 50 reconciliation-api

## 十三、验收结果

- Python 自动化测试：104/104 PASS。
- HTTP 身份认证：6/6 PASS。
- 安全加固后回归测试：8/8 PASS。
- PostgreSQL 真实读写：PASS。
- API 重启及历史数据恢复：PASS。
- 非 root 和只读根文件系统：PASS。

以上结果来自已验证的本地开发环境。

## 十四、生产部署限制

当前部署仅完成本地环境验收。
公网生产部署前仍需补充 HTTPS、密钥管理、备份恢复、监控告警、安全扫描及运维测试。

生产发布状态：NOT APPROVED。