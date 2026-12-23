# 项目约定：DeepSeek 聊天页面

## 技术栈
- 前端：React + Vite（JavaScript/JSX），`react-markdown` + `remark-gfm` + `rehype-highlight`
- 后端：FastAPI + SQLAlchemy 2.x + PyMySQL，`httpx` 调 DeepSeek API，PyJWT + bcrypt
- 数据库：MySQL 8.0
- 部署：Docker + Docker Compose（frontend / backend / mysql 三容器）

## 目录
- `backend/app/`：`main.py`（入口）、`config.py`、`database.py`、`models.py`、`schemas.py`、`security.py`、`deepseek.py`、`routers/`
- `backend/tests/`：pytest 单元测试
- `frontend/src/`：`App.jsx`、`api.js`、`components/`、`styles/`
- `docs/`：规格设计与接口文档
- `plans/`：开发计划
- `tests/e2e/`：Playwright 端到端测试

## 启动 / 测试 / 构建
- 后端本地：`cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000`
- 后端测试：`cd backend && uv run pytest`
- 前端本地：`cd frontend && pnpm install && pnpm dev`
- 前端构建：`cd frontend && pnpm build`
- 容器部署：`docker compose up -d --build`

## 代码风格
- 后端：类型注解、Pydantic 模型校验、路由按模块拆分、统一 `{detail: ...}` 错误格式
- 前端：函数组件 + hooks、CSS 变量统一主题色、不引入 UI 组件库
- 密钥只放 `.env`（不入库），示例放 `.env.example`

## Gitflow（必须严格遵守）
1. 分支：`main`（主分支）、`dev`（集成分支）、`feature/<task>`（功能分支）。
2. **禁止**向 `main` 直接修改、提交、推送；`main` 只接受通过 PR 从 `dev` 合并。
3. 所有任务必须基于 `dev` 新建 `feature/<task>` 分支，开发完成后合并回 `dev`（`--no-ff`），再删除该 feature 分支。
4. 功能完成后推送 `dev` 到远程，创建 `dev -> main` 的 PR 并合并。
5. 远程 `main` 已配置分支保护：不允许删除、不允许直接推送、必须 PR 合并。

## 禁改文件
- `.env`（含密钥，不入库）
- `docs/` 下已评审的接口契约需与实现同步更新，不得悄悄偏离
