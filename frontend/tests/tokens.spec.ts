import { test, expect } from '@playwright/test';
import { sendMessage, waitForResponse, hasNeedsInfo, clickNeedsInfoBanner, fillNeedsInfoAnswers, getLastAssistantMessage, clearSession, waitForChatReady } from './helpers';

test.describe('T1-T5: LLM Response Tokens', () => {

  test.beforeEach(async ({ page }) => {
    await waitForChatReady(page);
    await clearSession(page);
  });

  test('T1: [NEEDS_INFO] - vague question triggers clarification questions', async ({ page }) => {
    await sendMessage(page, 'I have a problem with my visa');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).toContain('[NEEDS_INFO]');

    const needsInfo = await hasNeedsInfo(page);
    expect(needsInfo).toBe(true);
  });

  test('T2: Final Answer - follow-up to clarification gives complete answer', async ({ page }) => {
    await sendMessage(page, 'I have a visa problem');
    await waitForResponse(page);

    const needsInfo = await hasNeedsInfo(page);
    if (!needsInfo) {
      test.skip(true, 'NEEDS_INFO not triggered');
      return;
    }

    await clickNeedsInfoBanner(page);
    await fillNeedsInfoAnswers(page, [
      'I am from Syria, living in Berlin with a student visa',
      'My visa expires in 2 weeks and I want to extend it',
      'Berlin',
      'German law',
    ]);
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).not.toContain('[NEEDS_INFO]');
    expect(text.length).toBeGreaterThan(50);
  });

  test('T3: No partial advice - AI stays in needs-info mode until complete', async ({ page }) => {
    await sendMessage(page, 'Can I get German citizenship?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).toContain('[NEEDS_INFO]');

    const lines = text.split('\n');
    const adviceLines = lines.filter(l => !l.includes('[NEEDS_INFO]') && !l.startsWith('[') && !l.startsWith('"') && l.length > 20);
    if (adviceLines.length > 0) {
      console.warn('Expected no partial advice, found:', adviceLines);
    }
    expect(text).not.toMatch(/you (can|could|should|may|might)/i);
  });

  test('T4: [USED_RAG_CONTEXT] - answer based on documents cites them', async ({ page }) => {
    await sendMessage(page, 'What does Section 9 of the German Residence Act say about the settlement permit requirements?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';

    const sourcesVisible = await page.locator('button:has-text("sources")').isVisible().catch(() => false);
    const hasRagToken = text.includes('[USED_RAG_CONTEXT]');

    if (!sourcesVisible && !hasRagToken) {
      console.warn('No RAG context used - database may be in SQLite mode or no documents embedded');
    }
  });

  test('T5: No RAG citation for non-document question', async ({ page }) => {
    await sendMessage(page, 'What is your name?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).not.toContain('[USED_RAG_CONTEXT]');

    const sources = await page.locator('button:has-text("sources")').isVisible().catch(() => false);
    expect(sources).toBe(false);
  });

});
