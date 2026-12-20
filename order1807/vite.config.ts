import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 本地原生进程用 127.0.0.1:8000；docker compose 内由环境变量指向 backend:8000。
const apiTarget = process.env.API_TARGET || 'http://127.0.0.1:8000';
const proxy = {
  '/api': apiTarget,
  '/healthz': apiTarget,
};

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy,
  },
  preview: {
    host: '0.0.0.0',
    port: 5173,
    proxy,
  },
});
