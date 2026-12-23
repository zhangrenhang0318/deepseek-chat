# DeepSeek 聊天页面

基于 React + FastAPI + MySQL 的 DeepSeek 聊天应用，支持登录注册、SSE 流式对话、Markdown 流式渲染、深度思考、联网搜索、模型切换（Flash / V4 Pro）与会话管理。

## 目录结构

```
.
├── backend/            # FastAPI 后端
├── frontend/           # React (Vite) 前端
├── docs/               # 规格设计、架构与接口文档
├── plans/              # 开发计划
├── tests/e2e/          # 端到端测试脚本
├── docker-compose.yml  # 前端 + 后端 + MySQL 编排
└── CLAUDE.md           # 项目约定（含 gitflow 规则）
```

## 快速开始

详见 `docs/` 与 `CLAUDE.md`。一键启动（Docker）：

```bash
cp .env.example .env   # 填入 DEEPSEEK_API_KEY 等配置
docker compose up -d --build
```

- 前端：http://localhost:5173
- 后端 API 文档：http://localhost:8000/docs
