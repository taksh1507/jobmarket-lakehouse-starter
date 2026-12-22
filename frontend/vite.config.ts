import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    // GitHub Pages serves a project site under /<repository>/
    base: process.env.BASE_PATH ? `${process.env.BASE_PATH.replace(/\/$/, "")}/` : "/",
    plugins: [react()],
    server: {
      port: 5173,
      proxy: Object.fromEntries(
        ["/api", "/health", "/docs", "/redoc", "/openapi.json"].map((path) => [
          path,
          {
            target: env.JOBMARKET_BACKEND_URL || "http://127.0.0.1:8010",
            changeOrigin: true,
            ...(env.JOBMARKET_API_KEY
              ? { headers: { "X-API-Key": env.JOBMARKET_API_KEY } }
              : {}),
          },
        ]),
      ),
    },
    build: { chunkSizeWarningLimit: 650 },
  };
});
