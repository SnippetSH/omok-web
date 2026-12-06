import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// localhost 전용. /api 는 로컬 AI 서버(server/main.py, 8010 포트)로 넘긴다.
// 이미 떠 있는 서버를 건드리지 않고 옆에 하나 더 띄울 때는 포트를 환경 변수로 바꾼다 (.claude/launch.json 의 omok-web-dev)
const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: Number(env.OMOK_WEB_PORT ?? 5173),
    strictPort: true,
    proxy: {
      "/api": `http://127.0.0.1:${env.OMOK_API_PORT ?? 8010}`,
      "/query": `http://127.0.0.1:${env.OMOK_API_PORT ?? 8010}`,  // 관리자 페이지 (server/admin_page.py)
    },
  },
});
