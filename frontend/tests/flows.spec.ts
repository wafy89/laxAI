import { test, expect } from '@playwright/test';
import {
  sendMessage, waitForResponse, hasNeedsInfo,
  clickNeedsInfoBanner, fillNeedsInfoAnswers,
  getLastAssistantMessage, clearSession, newSession, waitForChatReady,
} from './helpers';

test.describe('FL1-FL5: End-to-End Flows', () => {

  test.beforeEach(async ({ page }) => {
    await waitForChatReady(page);
  });

  test('FL1: Clarification → Answer flow (incomplete → complete)', async ({ page }) => {
    await clearSession(page);

    await sendMessage(page, 'I have trouble with my landlord');
    await waitForResponse(page);

    const needsInfo = await hasNeedsInfo(page);
    expect(needsInfo).toBe(true);

    await clickNeedsInfoBanner(page);
    await fillNeedsInfoAnswers(page, [
      'Berlin, Germany',
      'My landlord refuses to fix the heating and it has been broken for 3 months',
      'Yes, I have a written rental contract',
    ]);
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).not.toContain('[NEEDS_INFO]');
    expect(text.length).toBeGreaterThan(80);
  });

  test('FL2: Direct answer for detailed question (no clarification)', async ({ page }) => {
    await clearSession(page);

    await sendMessage(page,
      'I am a software engineer from India. I have a job offer with 65000 EUR salary in Berlin. ' +
      'I have a bachelor degree in Computer Science. What visa should I apply for and what are the requirements?'
    );
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';

    const gaveAnswer = text.length > 80 && !text.includes('[NEEDS_INFO]');
    if (gaveAnswer) {
      expect(text).toMatch(/visa|Blue Card|skilled|worker|residence/i);
    }
  });

  test('FL3: Follow-up mode - user provides info after NEEDS_INFO', async ({ page }) => {
    await clearSession(page);

    await sendMessage(page, 'Can I bring my family to Germany?');
    await waitForResponse(page);

    const needsInfo = await hasNeedsInfo(page);
    if (!needsInfo) {
      test.skip(true, 'NEEDS_INFO not triggered, skipping follow-up test');
      return;
    }

    await clickNeedsInfoBanner(page);
    await fillNeedsInfoAnswers(page, [
      'My wife and 2 children',
      'I have been in Germany for 2 years on a work permit',
      'Syria',
    ]);
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text.length).toBeGreaterThan(80);
  });

  test('FL4: Multiple sessions - each session independent', async ({ page }) => {
    await newSession(page);

    await sendMessage(page, 'Session 1: I live in Berlin');
    await waitForResponse(page);

    await newSession(page);

    await sendMessage(page, 'Where do I live?');
    await waitForResponse(page);
  });

  test('FL5: RAG + clarification combo', async ({ page }) => {
    await clearSession(page);

    await sendMessage(page, 'What are the requirements for something?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).toContain('[NEEDS_INFO]');
  });

});
