import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 售前独立调试端口 5174；/api/presale 代理到自己的后端 8001
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5174,
    proxy: {
      '/api/presale': { target: 'http://127.0.0.1:8001', changeOrigin: true },
    },
  },
});
