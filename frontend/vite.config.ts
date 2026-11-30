import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: {
    manifest: true,
    rolldownOptions: {
      output: {
        strictExecutionOrder: true,
        codeSplitting: {
          groups: [
            {
              name: "react-runtime",
              test: /node_modules\/(react|react-dom|scheduler)\//,
              priority: 30,
            },
            {
              name: "charts",
              test: /node_modules\/(recharts|d3-[^/]+)\//,
              priority: 20,
              maxSize: 300000,
            },
            {
              name: "three",
              test: /node_modules\/three\//,
              priority: 20,
              maxSize: 300000,
            },
            {
              name: "scene-support",
              test: /node_modules\/(@react-three|three-stdlib|maath|meshline)\//,
              priority: 10,
              maxSize: 300000,
            },
          ],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.ts",
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
});
