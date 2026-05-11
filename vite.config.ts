import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const configPath = resolve(__dirname, 'demo.config.json');
const demoConfig = JSON.parse(readFileSync(configPath, 'utf8')) as {
  apiPort: number;
  webPort: number;
};

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    open: true,
    port: demoConfig.webPort,
    proxy: {
      '/api': `http://127.0.0.1:${demoConfig.apiPort}`,
    },
  },
});
