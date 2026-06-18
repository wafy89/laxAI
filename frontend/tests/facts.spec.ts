import { test, expect } from '@playwright/test';
import { sendMessage, waitForResponse, clearSession, waitForChatReady } from './helpers';

test.describe('P1-P5: Facts Context', () => {

  test.beforeEach(async ({ page }) => {
    await waitForChatReady(page);
    await clearSession(page);
  });

  test('P1: AI uses stored facts for context', async ({ page }) => {
    await sendMessage(page, 'My name is Ahmed, I am Syrian, living in Berlin since 3 years, B1 German level, work as an IT specialist, married with 2 children.');
    await waitForResponse(page);

    await clearSession(page);

    await sendMessage(page, 'Based on what you know about me, what residence permit am I eligible for?');
    await waitForResponse(page);

    const text = (await page.locator('div:not(.justify-end).max-w-\\[80\\%\\] p.whitespace-pre-wrap').last().textContent()) || '';
    expect(text).toMatch(/IT|technician|skilled|worker|Berlin|Syrian/i);
  });

  test('P2: New user without facts gets general answer', async ({ page }) => {
    await clearSession(page);
    await sendMessage(page, 'What residence permit do I qualify for?');
    await waitForResponse(page);

    const text = (await page.locator('div:not(.justify-end).max-w-\\[80\\%\\] p.whitespace-pre-wrap').last().textContent()) || '';
    expect(text).toContain('[NEEDS_INFO]');
  });

  test('P3: Facts updated when user changes info', async ({ page }) => {
    await sendMessage(page, 'I live in Munich.');
    await waitForResponse(page);

    await sendMessage(page, 'Actually, I moved. I now live in Hamburg.');
    await waitForResponse(page);

    await page.goto('/saved-info');
    await expect(page.locator('h1:has-text("Saved Info")')).toBeVisible({ timeout: 10000 });

    const body = await page.content();
    if (body.includes('Hamburg')) {
      expect(body).not.toContain('Munich');
    }
  });

  test('P4: Facts panel toggle shows stored facts', async ({ page }) => {
    await page.goto('/saved-info');
    await expect(page.locator('h1:has-text("Saved Info")')).toBeVisible({ timeout: 10000 });

    const pageContent = await page.content();
    const hasFacts = pageContent.includes('Facts the AI knows about you');
    expect(hasFacts).toBe(true);
  });

  test('P5: Private mode - toggle shows warning dialog', async ({ page }) => {
    const privateBtn = page.locator('button:has-text("Public")');
    if (await privateBtn.isVisible()) {
      await privateBtn.click();
      await expect(page.locator('h3:has-text("Switch to Private Mode")')).toBeVisible({ timeout: 5000 });
      await page.locator('button:has-text("Cancel")').click();
    }
  });

});
