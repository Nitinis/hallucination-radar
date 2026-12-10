import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { cspPlugin } from "./csp.js";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  return {
    plugins: [react(), cspPlugin(env.VITE_HALRADAR_API_URL)],
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test-setup.js"],
      globals: true,
      css: false,
    },
  };
});
