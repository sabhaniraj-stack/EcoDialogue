import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The browser calls /api/*; Vite forwards it to the FastAPI server, so the API key and CORS never matter to the page.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } },
  },
  // the same proxy for `vite preview`, which serves the production build (used by scripts/ui_check.py --prod)
  preview: {
    port: 4173,
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } },
  },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/setupTests.js" },
});
