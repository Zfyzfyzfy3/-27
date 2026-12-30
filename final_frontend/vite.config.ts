import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 纯前端样例：暂无后端请求，聊天回复由本地 mock 生成
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
  },
});
