# final_frontend · 统一前端

小米电视智能客服前端界面，侧边栏切换三个模块：**售前 / 售后1 / 售后2**。
当前为**纯前端展示版**：每个模块是一个独立对话框，回复由本地 mock 规则生成，不请求后端。

技术栈：React 18 + TypeScript + Vite + Ant Design 5 + React Router 6。

## 目录结构

```text
final_frontend/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
└── src/
    ├── main.tsx              # 入口，AntD 中文化 + 小米橙主题
    ├── router/index.tsx      # /presale、/aftersale、/repair
    ├── layouts/MainLayout.tsx# 侧边栏 + 内容区
    ├── components/ChatPanel.tsx  # 通用对话框（消息列表、快捷提问、输入框）
    ├── pages/Presale/        # 售前页面
    ├── pages/Aftersale/      # 售后1页面
    ├── pages/Repair/         # 售后2页面
    ├── mock/replies.ts       # 本地模拟话术（按关键词匹配）
    ├── types/chat.ts
    └── styles/index.css
```

## 运行

```bash
cd final_frontend
npm install
npm run dev      # http://127.0.0.1:5173 ，默认进入 /presale
npm run build    # 类型检查 + 构建
```

## 功能说明

- 侧边栏三个入口对应三个路由，每个路由渲染一个独立对话界面。
- 每个对话界面包含：开场问候、快捷提问 chips、消息气泡（用户 / 助手）、输入中动画、Enter 发送 / Shift+Enter 换行。
- 输入问题后 650ms 展示本地 mock 回复，无任何网络请求。
- 后续接入真实 Agent 时，把 `src/mock/replies.ts` 的调用替换为对应后端接口（`/api/presale|aftersale|repair/chat`）即可。

## 待办

- [ ] 配置 Vite 代理对接三个后端（8001 / 8002 / 8003）
- [ ] 将各成员页面与真实接口合并进来
