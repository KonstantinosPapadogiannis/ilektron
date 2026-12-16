import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Dev server sits behind Caddy on :8740, which proxies / here and /api to the API.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    host: "127.0.0.1",
    port: 5273,
    strictPort: true,
    hmr: { clientPort: 8740 },
  },
  css: {
    modules: { localsConvention: "camelCaseOnly" },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/setupTests.ts"],
    // Every test that stubs fetch gets the real one back afterwards.
    unstubGlobals: true,
    include: ["src/**/*.{test,spec}.{ts,tsx}"],
    css: { modules: { classNameStrategy: "non-scoped" } },
  },
});
