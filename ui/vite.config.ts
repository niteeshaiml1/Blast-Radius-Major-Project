import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `npm run dev` serves the UI on :5173 and forwards API calls to `blast serve` on :8765.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../src/blast_radius/server/static", emptyOutDir: true, chunkSizeWarningLimit: 900 },
  server: {
    proxy: { "/api": { target: "http://127.0.0.1:8765", ws: true } },
  },
});
