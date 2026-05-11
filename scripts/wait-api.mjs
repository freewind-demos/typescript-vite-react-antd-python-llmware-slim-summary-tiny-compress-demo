import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const configPath = resolve(process.cwd(), 'demo.config.json');
const demoConfig = JSON.parse(readFileSync(configPath, 'utf8'));
const deadline = Date.now() + 120000;
const healthUrl = `http://127.0.0.1:${demoConfig.apiPort}/api/health`;

while (Date.now() < deadline) {
  try {
    const response = await fetch(healthUrl);

    if (response.ok) {
      process.exit(0);
    }
  } catch (error) {
    // 服务未起前会连不上，这里继续轮询即可。
  }

  await new Promise((resolveDelay) => {
    setTimeout(resolveDelay, 1000);
  });
}

console.error(`[wait-api] timeout: ${healthUrl}`);
process.exit(1);
