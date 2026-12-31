import { existsSync, readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

const REAL_JOBS = new URL("../backend/.local/web.json", import.meta.url);

/**
 * While developing, shows the jobs from `coop export` in place of the made-up ones. They come with a personal
 * profile, so this only happens in the dev server. A build never sees the file.
 */
const realJobs: Plugin = {
  name: "real-jobs",
  apply: (_, { command, mode }) => command === "serve" && mode === "development",
  configureServer(server) {
    server.middlewares.use("/data/jobs.json", (_request, response, next) => {
      if (!existsSync(REAL_JOBS)) return next();
      response.setHeader("Content-Type", "application/json");
      response.end(readFileSync(REAL_JOBS));
    });
  },
};

/** Search engines have no use for a login page. */
const notInSearch: Plugin = {
  name: "not-in-search",
  apply: (_, { mode }) => mode === "private",
  transformIndexHtml: () => [
    { tag: "meta", attrs: { name: "robots", content: "noindex" }, injectTo: "head" },
  ],
};

export default defineConfig({
  // Relative links, so the built site works in any folder.
  base: "./",
  plugins: [react(), realJobs, notInSearch],
  // The private version only accepts files from its own address, and an inlined file has none.
  build: { assetsInlineLimit: 0 },
  test: { environment: "jsdom", setupFiles: ["src/test-setup.ts"], restoreMocks: true },
});
