# DeepSeek 聊天页面

基于 React + FastAPI + MySQL 的 DeepSeek 聊天应用（vibe coding 实现）。

## 功能

- 用户注册 / 登录（JWT + bcrypt），会话与消息按用户隔离
- SSE 流式对话输出，支持停止生成、重新生成
- Markdown 流式渲染（GFM 表格/列表/引用 + 代码高亮）
- 深度思考：展示模型推理过程（可折叠），随消息入库
- 联网搜索：模型通过函数调用触发必应检索，回答附参考来源
- 模型切换：DeepSeek-V4.1-Flash / DeepSeek-V4-Pro
- 会话管理：会话列表、新建、重命名、删除
- 侧边栏显示账户余额（上游不支持时显示「—」）

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | React 18 + Vite，react-markdown + remark-gfm + rehype-highlight |
| 后端 | FastAPI + SQLAlchemy 2 + PyMySQL + httpx，PyJWT + bcrypt |
| 上游模型 | 火山方舟 Ark OpenAI 兼容接口（`DEEPSEEK_BASE_URL` 可切换） |
| 数据库 | MySQL 8.0 |
| 部署 | Docker + Docker Compose（frontend / backend / mysql） |

## 目录结构

```
.
├── backend/            # FastAPI 后端（app/ + tests/ + Dockerfile）
├── frontend/           # React 前端（src/ + nginx.conf + Dockerfile）
├── docs/               # 规格设计、架构接口设计、测试报告、截图
├── plans/              # 开发计划
├── tests/e2e/          # Playwright 端到端测试脚本
├── docker-compose.yml  # 三容器编排
├── .env.example        # 环境变量模板
└── CLAUDE.md           # 项目约定（含 gitflow 规则）
```

## 快速开始（Docker）

```bash
cp .env.example .env   # 填入 DEEPSEEK_FLASH_API_KEY / DEEPSEEK_PRO_API_KEY
docker compose up -d --build
```

- 前端：http://localhost:5173
- 后端 API 文档：http://localhost:8001/docs
- MySQL：`localhost:3307`（库 `deepseek_chat`，账号见 `.env`）

## 本地开发

```bash
# 后端（需先启动 MySQL，可用 docker compose up -d db）
cd backend
cp ../.env .env
uv sync
uv run uvicorn app.main:app --reload --port 8000

# 前端（Vite 已代理 /api 到 localhost:8000）
cd frontend
pnpm install
pnpm dev
```

## 测试

```bash
# 后端单元测试
cd backend && uv run pytest -q

# 前端构建
cd frontend && pnpm build

# 端到端测试（需容器已启动，使用本机 Chrome）
cd tests/e2e && pnpm install && node run.mjs
```

## 环境变量

| 变量 | 说明 |
|---|---|
| `DEEPSEEK_BASE_URL` | 上游兼容接口地址，默认火山方舟 `https://ark.cn-beijing.volces.com/api/v3` |
| `DEEPSEEK_FLASH_API_KEY` / `DEEPSEEK_FLASH_MODEL` | Flash 模型的 Key 与上游模型名（默认 `deepseek-v4-1-flash-261214`） |
| `DEEPSEEK_PRO_API_KEY` / `DEEPSEEK_PRO_MODEL` | V4 Pro 模型的 Key 与上游模型名（默认 `deepseek-v4-pro-ga-260813`） |
| `DEEPSEEK_API_KEY` | 兜底 Key（可选） |
| `SEARCH_BASE_URL` | 联网搜索数据源，默认 `https://cn.bing.com/search`（RSS） |
| `JWT_SECRET` | JWT 签名密钥 |
| `MYSQL_*` | MySQL 初始化账号、密码、库名 |

> 注意：`deepseek-v4-pro-ga-260813` 需要在火山方舟控制台开通后才能调用，未开通时界面会显示上游返回的错误提示。

## Gitflow

- `main`：主分支，受保护（禁止删除、禁止直接推送、必须通过 PR 合并）
- `dev`：集成分支
- `feature/<task>`：功能分支，从 dev 切出，完成后 `--no-ff` 合并回 dev 并删除
