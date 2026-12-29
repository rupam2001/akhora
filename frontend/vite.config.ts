import { fileURLToPath } from 'node:url';
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const path = (relative: string) => fileURLToPath(new URL(relative, import.meta.url));

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Run the backend with AKHORA_TOKEN=dev AKHORA_PORT=8790 while developing.
  server: {
    proxy: { '/api': { target: 'http://127.0.0.1:8790', ws: true, headers: { 'x-akhora-token': 'dev' } } },
  },
  resolve: {
    alias: [
      { find: '@/tailwind.config', replacement: path('./tailwind.config.ts') },
      { find: '@', replacement: path('./src') },
    ],
  },
});
