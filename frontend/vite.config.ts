import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

// In development, the Vite server proxies the API to Django so the browser sees a single origin
// (this is what lets the session cookie and the CSRF protection work without any CORS setup).
export default defineConfig(({ mode }) => {
  const backend = loadEnv(mode, ".", "VITE_").VITE_BACKEND_URL || "http://localhost:8000";
  return {
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": backend,
      "/admin": backend,
      "/static": backend,
    },
  },
  // assetsInlineLimit 0: fonts must stay real files, because the nginx policy only allows font-src 'self'.
  build: { sourcemap: false, target: "es2022", assetsInlineLimit: 0 },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
};
});
