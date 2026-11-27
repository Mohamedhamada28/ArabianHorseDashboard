import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    fs: {
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem,xlsx,sqlite,joblib}",
        "**/.git/**",
        "**/archive/**",
        "**/data/**",
        "**/backend/**",
        "**/outputs/**",
        "**/work/**",
      ],
    },
    proxy: {
      "/api/v1": { target: "http://127.0.0.1:8002", changeOrigin: true },
    },
  },
});
