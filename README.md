# Pebble

安全优先的个人 AI 助手：在 OpenClaw 的配置与技能架构之上，叠加零信任安全（加密配置、技能安全网关、沙箱与特权提升）。

---

## 🚀 快速开始

```powershell
# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置 Vault 密码
$env:PEBBLE_VAULT_PASSWORD="your-password"

# 3. 启动
python -m src.main
```

详细文档见下文。

详见 [plan.md](plan.md)。

## Phase 1 完成项

- **目录结构**：`src/`（config、utils、privilege）、`configs/`、`vendor/`、`tests/`
- **`src/utils/crypto.py`**：AES-256-GCM 加密数据，Argon2 密钥派生与密码哈希
- **`src/config/`**：Pydantic 严格 schema、敏感键检测与加密、分层加载（default + user）、环境变量替换
- **`pebble-escalate`**：Rust 项目骨架（`Cargo.toml` + `escalate_src/main.rs`），Phase 3 实现签名校验与 OS 认证
- **测试**：`tests/test_config_encryption.py` — 验证含 API key 的配置落盘加密、解密加载正确、错误密钥解密失败

## Phase 2 完成项

- **`src/security/ssg.py`**：技能安全网关 — AST 禁止 eval/exec/__import__/open、禁止 import os/subprocess/sys/socket/requests、禁止 os.system；敏感信息扫描；可选 Ed25519 签名校验
- **`src/sandbox/context.py`**：SafeContext — 为 os、subprocess、requests、socket 提供安全 mock，全部导向 ExecutorFactory
- **`src/sandbox/executor.py`**：ExecutorFactory + SandboxedExecutor（受限 subprocess，Phase 3 接入 Escalator）
- **`src/skills/loader.py`**：安全加载 — 源码 → SSG → compile → 注入 SafeContext → 实例化 PebbleBaseSkill 子类
- **`src/skills/base.py`**：PebbleBaseSkill 基类；`src/skills/registry.py`：从目录发现并加载技能
- **测试**：`tests/test_phase2_ssg_sandbox_loader.py` — 15 个用例（禁止 eval/exec/import os、硬编码密钥拒绝、安全技能加载、SafeContext 走 Executor）

## Phase 3 完成项

- **`escalate_src/main.rs`**：`pebble-escalate` Rust 二进制 — 从 stdin 读取签名 JSON 包（payload + signature），可扩展签名校验与 OS Auth，一次性执行命令并以 JSON 结构返回 `{returncode, stdout, stderr, timed_out}`
- **`src/privilege/client.py`**：`EscalatorClient` — 组装 JSON envelope，经 stdin 调用二进制，处理超时/二进制缺失，将结果封装为 `ExecResult`
- **`src/sandbox/executor.py`**：`ExecutorFactory` 支持注入 EscalatorClient；`requires_root=True` 时从沙箱路由到特权路径
- **测试**：`tests/test_phase3_privilege.py` — 3 个用例（校验 JSON 协议、缺失二进制错误处理、ExecutorFactory 在 requires_root=True 时确实走特权路径）

## Phase 4 完成项

- **`skills_repo/`**：提供示例技能 `echo`、`run_cmd`（通过 SafeContext 的 `subprocess.run` 执行）
- **`tools/migrate_openclaw_skills.py`**：迁移脚本（在你把 OpenClaw clone 到 `vendor/openclaw` 后可运行，将技能文件复制并尝试包装为 `PebbleBaseSkill`）
- **`src/memory/vault.py`**：最小 Vault（SQLite 存密文，AES-GCM；key 由 Vault password + salt 派生），支持 kv 与 facts
- **`src/memory/extractor.py`**：最小事实抽取 + PII mask（邮箱/电话/ID）
- **`src/brain/`**：`router.py`（关键词路由）、`planner.py`（最小 ReAct：路由→可选 Ollama 决策→调用技能→写入 Vault）、`ollama_client.py`（本地 Ollama HTTP）
- **`src/main.py`**：增加最小交互式循环：加载 config→加载技能→（可选）Vault/Ollama→planner.handle
- **测试**：`tests/test_phase4_e2e_security.py` — 恶意技能被 SSG 拒绝、沙箱路径走 Executor、requires_root 走 Escalator

## Phase 5 完成项（最小闭环）

- **`src/channels/base.py`**：Channel 抽象 + 最小身份绑定（`channel:remote_user_id`）
- **`src/channels/approval.py`**：待审批队列（加密存入 Vault facts，tag 区分来源）
- **`src/channels/cli.py`**：本地 CLI：`/pending` 查看待审批，`/approve <id>` 本地确认并执行（走 `ExecutorFactory` + `EscalatorClient`）
- **`src/channels/feishu.py`**：FastAPI webhook：支持 `url_verification`；收到事件后入队待审批并返回 `approval_id`
- **依赖**：新增 `fastapi`、`uvicorn`
- **测试**：`tests/test_phase5_feishu_webhook.py` — webhook 验证与入队测试；全量测试目前 `28 passed`

## 安装（开发者/本机）

### 默认安装目录

Pebble 默认安装到用户主目录下，可通过环境变量 `PEBBLE_HOME` 自定义：

| 变量 | 说明 | 默认值 (Windows) | 默认值 (Linux/macOS) |
|------|------|----------------|-------------------|
| `PEBBLE_HOME` | Pebble 主目录 | `%USERPROFILE%\Pebble` | `~/Pebble` |

### 方式 A：安装到默认目录

```powershell
# 创建安装目录并复制文件
$InstallDir = "$env:USERPROFILE\Pebble"
Copy-Item -Recurse D:\project\Pebble $InstallDir

# 设置环境变量
$env:PEBBLE_HOME = $InstallDir
$env:PEBBLE_VAULT_PASSWORD = "your-password"

# 运行
C:\Pebble\python.exe -m src.main
```

### 方式 B：自定义目录

```powershell
$env:PEBBLE_HOME = "D:\MyPebble"
pip install -r requirements.txt
```

### 方式 C：包化安装（得到 `pebble` 命令）

```powershell
cd D:\project\Pebble
py -m pip install -e .
pebble --help
```

### Windows 常驻（计划任务）

```powershell
# 先持久化 Vault 密码（示例）
setx PEBBLE_VAULT_PASSWORD "your-strong-pass"

# 注册开机/登录自启任务（当前用户）
powershell -ExecutionPolicy Bypass -File tools\windows\register_pebble_task.ps1 -TaskName PebbleServer -Host 127.0.0.1 -Port 8000
```

### 卸载

如果使用包化安装，卸载方式：

```powershell
pip uninstall pebble
```

完全清理（包括配置和数据）：

```powershell
# 删除 Pebble 安装目录（默认 C:\Pebble）
Remove-Item -Recurse -Force C:\Pebble

# 删除 Vault 数据库（如在其它位置）
Remove-Item -Force $env:USERPROFILE\.pebble\vault.db

# 删除计划任务（如有）
Unregister-ScheduledTask -TaskName PebbleServer -Confirm:$false
```

## 快速开始

### 1. 克隆项目

```bash
git clone <pebble-repo-url>
cd Pebble
```

### 2. 安装依赖

```bash
# 方式一：使用安装脚本
python install.py

# 方式二：手动安装
pip install -r requirements.txt
```

### 3. 配置模型（可选）

编辑 `configs/model_config.yaml`:

```yaml
default_model: kimi
models:
  kimi:
    provider: kimi
    api_key: ${KIMI_API_KEY}
    base_url: https://api.moonshot.cn/v1
    model_name: kimi-k2.5
```

### 4. 启动服务

```bash
# CLI 交互模式
python -m src.main

# 服务器模式（支持飞书）
$env:PEBBLE_VAULT_PASSWORD="your-password"
py -m src.main --server
```

### 5. 使用

- 直接发送命令 → 自动创建待审批任务
- `!root <command>` → 需要管理员权限
- `/help` → 查看帮助
- `/status` → 查看状态

## 配置文件结构 (OpenClaw 风格)

Pebble 使用分层配置文件 (从低优先级到高优先级):

1. **`configs/default.yaml`** - 默认基础配置
2. **`configs/model_config.yaml`** - AI 模型配置 (可选)
3. **`configs/agent_config.yaml`** - Agent 行为配置 (可选)
4. **`configs/user_config.yaml`** - 用户覆盖配置

### 配置模型

```yaml
# model_config.yaml 示例
default_model: kimi
models:
  kimi:
    provider: kimi
    api_key: ${KIMI_API_KEY}
    base_url: https://api.moonshot.cn/v1
    model_name: kimi-k2.5
  gpt4o:
    provider: openai
    api_key: ${OPENAI_API_KEY}
    model_name: gpt-4o
```

```yaml
# agent_config.yaml 示例
execution:
  timeout: 300
  sandbox_enabled: true
  allow_privilege_escalation: true
security:
  require_signature: true
  allow_unsigned: false
  ssg_enabled: true
```

可选：加密用户配置并加载

```python
from pathlib import Path
from src.config.loader import load_config, save_user_config

save_user_config({"channels": {"feishu_app_secret": "your-secret"}}, user_password="your-pass", encrypt=True)
cfg = load_config(user_password="your-pass")
```

## 编译 pebble-escalate（需安装 Rust）

```bash
cargo build --release
# 二进制: target/release/pebble-escalate
```

## 安装 pebble-escalate（无 Rust：下载预编译 + 校验）

设置环境变量后运行安装脚本（**强烈建议**提供 SHA256；可选 Ed25519 签名验证）：

```powershell
$env:PEBBLE_ESCALATE_URL="https://<your-host>/pebble-escalate.exe"
$env:PEBBLE_ESCALATE_SHA256="<sha256-hex>"
# 可选：
# $env:PEBBLE_ESCALATE_SIG_B64="<base64 signature>"
# $env:PEBBLE_ESCALATE_PUBKEY_PEM_PATH="D:\\path\\pebble-escalate-ed25519.pub.pem"

py tools/install_pebble_escalate.py
```

安装目标路径：
- Windows：`src/privilege/bin/pebble-escalate.exe`
- 其它：`src/privilege/bin/pebble-escalate`

## 飞书配置

### 连接模式

Pebble 支持两种飞书连接模式（与 OpenClaw 一致）：

| 模式 | 说明 | 需要 verification_token |
|------|------|----------------------|
| **WebSocket (默认)** | 长连接，自动重连 | ❌ 不需要 |
| Webhook | 短连接，需要公网回调 | ✅ 需要 |

### 1. 创建飞书应用

1. 打开 [飞书开放平台](https://open.feishu.cn/)
2. 创建企业自建应用
3. 获取 `App ID` 和 `App Secret`

### 2. 配置应用权限

需要开通以下权限：
- `im:message:send_as_bot` - 发送消息
- `im:message:reply` - 回复消息
- `im:resource:upload` - 上传图片/文件
- `im:chat:member.bot:added` - 机器人被添加到群聊
- `im:chat:member.bot:removed` - 机器人被移出群聊
- `im:chat:chat:created` - 群聊创建事件

### 3. 配置事件订阅（仅 Webhook 模式）

如果使用 Webhook 模式，需要配置事件订阅：
- URL: `https://<你的服务器>/feishu/webhook`
- 需要验证 `verification_token`

WebSocket 模式不需要配置事件订阅。

### 4. 启动飞书服务

```powershell
# WebSocket 模式（默认，无需 verification_token）
$env:PEBBLE_VAULT_PASSWORD="your-strong-pass"
$env:PEBBLE_FEISHU_APP_ID="cli_xxxxx"
$env:PEBBLE_FEISHU_APP_SECRET="your-app-secret"

# 启动服务器
py -m src.main --server
```

或者在 `configs/user_config.yaml` 中配置：

```yaml
channels:
  feishu_enabled: true
  feishu_app_id: "cli_xxxxx"
  feishu_app_secret: "your-app-secret"
  feishu_connection_mode: "websocket"  # 默认，无需 verification_token
```

如需使用 Webhook 模式：

```yaml
channels:
  feishu_enabled: true
  feishu_app_id: "cli_xxxxx"
  feishu_app_secret: "your-app-secret"
  feishu_verification_token: "your-token"
  feishu_connection_mode: "webhook"
```

## 开发节奏

按 plan.md 分阶段进行，Phase N 全部完成后再进入 Phase N+1。

---

## 🛠️ 技能系统

### 内置技能 (49 个)

| 分类 | 技能 |
|------|------|
| **基础** | echo, run_cmd, weather |
| **代码/Git** | github, gh-issues, coding-agent |
| **通讯** | slack, discord, imsg, wacli |
| **笔记** | obsidian, notion, apple-notes, bear-notes |
| **音乐** | spotify-player, songsee, sonoscli |
| **AI** | gemini, summarize, openai-image-gen, openai-whisper |
| **文件** | nano-pdf, video-frames |
| **密码** | 1password |
| **更多** | trello, tmux, xurl, healthcheck, session-logs, skill-creator, clawhub... |

### 使用技能

在 CLI 或飞书中直接调用：

```
> weather Beijing
🌤️ **Beijing**

Temperature: 15°C
Condition: Partly cloudy
Humidity: 45%
Wind: 12 km/h
```

### 安装额外 CLI 工具

部分技能需要安装对应 CLI 才能运行：

| 技能 | 依赖 CLI | 安装方式 |
|------|---------|---------|
| github | gh | `brew install gh` |
| xurl | xurl | `brew install xdevplatform/tap/xurl` |
| spotify-player | spotify-cli | `brew install spotify-cli` |
| notion | notion CLI | 见 notion 文档 |
| 1password | op | `brew install 1password-cli` |
