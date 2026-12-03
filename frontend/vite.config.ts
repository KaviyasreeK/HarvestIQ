import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { componentTagger } from "lovable-tagger";
import basicSsl from "@vitejs/plugin-basic-ssl";

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => ({
  server: {
    host: "::",
    port: 8080,
    https: {},
    hmr: {
      overlay: false,
    },
    // Proxy backend requests to local FastAPI uvicorn server running on 8000.
    // This avoids Mixed Content (HTTPS page fetching HTTP) and CORS errors.
    proxy: {
      "/disease-detect": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
        proxyTimeout: 120000,
        timeout: 120000,
      },
      "/recommend": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/chat": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
        proxyTimeout: 120000,
        timeout: 120000,
        bypass: (req) => {
          if (req.method !== "POST") {
            return req.url;
          }
          return null;
        },
      },
      "/recalculate-profit": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/health": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/weather": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/location-context": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/soil-npk": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      "/profit": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
      },
      // ── Marketplace (Buyer-Seller) API ──────────────────────────────────────
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false,
        proxyTimeout: 60000,
        timeout: 60000,
      },
    },
  },
  plugins: [
    react(),
    basicSsl(),
    mode === "development" && componentTagger(),
  ].filter(Boolean),
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
    dedupe: ["react", "react-dom", "react/jsx-runtime", "react/jsx-dev-runtime", "@tanstack/react-query", "@tanstack/query-core"],
  },
}));
