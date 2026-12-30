# zfy · 售前模块

智能小米电视机售前咨询 Agent，负责人：zfy。

## 目录结构（规划）

```text
zfy/
├── backend/     # 售前后端（Python + FastAPI），端口 8001
└── frontend/    # 独立调试前端（React + Vite + TS + AntD），端口 5174
```

## 负责内容

- 售前咨询问答（产品推荐、参数对比、选购建议等）
- 后端接口前缀：`/api/presale/*`
- 最终把页面迁移进 `final_frontend/` 侧边栏「售前」入口

## 技术栈（与团队统一）

- 后端：Python 3.11 + FastAPI + Uvicorn + Pydantic
- 前端：React 18 + TypeScript + Vite + Ant Design 5 + React Router 6

## 接口约定

```text
POST /api/presale/chat
入参：{ "session_id": "会话ID", "message": "用户问题" }
出参：{ "answer": "回答", "module": "presale", "owner": "zfy", "session_id": "会话ID" }
GET  /healthz   健康检查
```

## 启动约定

```bash
cd zfy/backend  && uvicorn app:app --reload --port 8001
cd zfy/frontend && npm run dev   # http://localhost:5174
```

## 待办

- [ ] 后端 Agent 实现（LLM + 小米电视售前知识库）
- [ ] 前端页面开发与联调
