import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: {
    // iOS 15 Safari — לא CSS/JS חדש מדי (היה באג אמיתי באייפון)
    target: ["es2020", "safari15"],
    cssTarget: ["safari15"],
  },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
