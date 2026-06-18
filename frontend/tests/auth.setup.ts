import { test as setup } from '@playwright/test';
import { mkdirSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));

const BASE_URL = process.env.TEST_BASE_URL || 'http://localhost:5173';

const TEST_EMAIL = process.env.TEST_EMAIL || `test-${Date.now()}@lexai.dev`;
const TEST_PASSWORD = process.env.TEST_PASSWORD || 'TestPass123!';

setup('authenticate', async ({ request }) => {
  const authFile = join(__dirname, '.auth', 'user.json');
  mkdirSync(join(__dirname, '.auth'), { recursive: true });

  // Use frontend proxy so cookies match the browser domain
  let loginRes = await request.post(`${BASE_URL}/api/v1/auth/login`, {
    data: { email: TEST_EMAIL, password: TEST_PASSWORD },
  });

  if (!loginRes.ok()) {
    const registerRes = await request.post(`${BASE_URL}/api/v1/auth/register`, {
      data: { email: TEST_EMAIL, password: TEST_PASSWORD },
    });
    if (!registerRes.ok()) {
      throw new Error(`Register failed: ${registerRes.status()} ${await registerRes.text()}`);
    }
    loginRes = await request.post(`${BASE_URL}/api/v1/auth/login`, {
      data: { email: TEST_EMAIL, password: TEST_PASSWORD },
    });
  }

  if (!loginRes.ok()) {
    throw new Error(`Login failed: ${loginRes.status()} ${await loginRes.text()}`);
  }

  await request.storageState({ path: authFile });
});
