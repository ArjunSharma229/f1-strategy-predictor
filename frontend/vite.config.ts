import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The browser runs on the host, so the dev server proxies /api to the
// backend (compose service name in Docker, localhost otherwise).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: "0.0.0.0",
    proxy: {
      "/api": {
        target: process.env.BACKEND_URL || "http://localhost:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
